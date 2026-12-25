"""Sample the surveyed horizon and cliff face. Never synthesize missing measurements."""

import hashlib
from http.client import HTTPException, IncompleteRead
import io
import shutil
import ssl
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen
import zipfile


def download(url, handle):
    """Fetch one survey tile into an empty file, waiting up to 85 s in total between four attempts.

    The survey server sometimes drops a transfer or answers 404 for a tile it serves
    minutes later. One lost tile would discard the whole package run. Local write
    errors, such as a full disk, stop at once.
    """
    for wait in (5, 20, 60, None):
        try:
            with urlopen(url, timeout=90) as response:
                shutil.copyfileobj(response, handle)
                # A dropped transfer of known length can end without an exception.
                if response.length:
                    raise IncompleteRead(b"", response.length)
            return
        except (URLError, HTTPException, ConnectionError, TimeoutError, ssl.SSLError) as error:
            if wait is None:
                raise OSError(f"Survey download failed four times: {url}: {error}") from error
            print(f"Survey download failed ({error}). Trying again in {wait} s: {url}", flush=True)
            handle.seek(0)
            handle.truncate()
            time.sleep(wait)


def prepare(source, output, survey):
    try:
        from PIL import Image
        import numpy as np
    except ImportError as error:
        raise ValueError("Preparing the horizon survey requires Pillow and NumPy.") from error

    # British National Grid easting and northing of the crop centre, in metres.
    # Average 4 × 4 adjacent 2 m measurements into each 8 m sample. Read the
    # original grid north first. Package only the crop, never the ZIP metadata.
    east, north = survey["centre"]
    grid = np.full((4096, 4096), np.nan, dtype=np.float32)
    output.parent.mkdir(parents=True, exist_ok=True)
    for tile, expected in survey["tiles"].items():
        with ((source / (tile + ".zip")).open("rb") if source else tempfile.TemporaryFile()) as handle:
            if not source:
                url = "https://environment.data.gov.uk/tiles/collections/survey/lidar_composite_dtm/2022/2/"
                download(url + tile, handle)
            with zipfile.ZipFile(handle) as archive:
                raster, = [entry for entry in archive.namelist() if entry.endswith("_DTM_2m.tif")]
                data = archive.read(raster)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Survey revision mismatch in {tile}")
        with Image.open(io.BytesIO(data)) as image:
            _, _, _, west, top, _ = image.tag_v2[33922]
            x = int(west - east + 4096) // 2
            y = int(north + 4096 - top) // 2
            left, right = max(0, x), min(4096, x + image.width)
            first, last = max(0, y), min(4096, y + image.height)
            grid[first:last, left:right] = np.asarray(image)[first - y:last - y, left - x:right - x]
    means = grid.reshape(1024, 4, 1024, 4).mean(axis=(1, 3), dtype=np.float64)
    heights = np.rint((means - survey["datumMetres"]) * 10)
    if not (grid.min() >= 0 and heights.min() >= -32768 and heights.max() <= 32767):
        raise ValueError("Incomplete or unrepresentable survey crop")
    output.write_bytes(heights.astype("<i2").tobytes())


def prepare_cliff(sources, output, joints):
    """Project the pinned rock faces for the private outcrop mesh and its shading."""
    import json
    import numpy as np
    from PIL import Image

    def project(source, size):
        mesh, = source.glob("*.gltf")
        model = json.loads(mesh.read_text())
        primitive = model["meshes"][0]["primitives"][0]

        def read(index, dtype):
            field = model["accessors"][index]
            view = model["bufferViews"][field["bufferView"]]
            return np.fromfile(mesh.with_suffix(".bin"), dtype=dtype, count=field["count"],
                               offset=view.get("byteOffset", 0) + field.get("byteOffset", 0))

        # prepare_outcrop writes packed float triples and uint32 triangle indices.
        vertices = read(primitive["attributes"]["POSITION"], "3<f4").astype(np.float64)
        indices = read(primitive["indices"], "<u4").reshape(-1, 3)
        a, b, c = vertices[indices].transpose(1, 2, 0)
        bx, by, bz = b - a
        cx, cy, cz = c - a
        det = bx * cy - cx * by
        bottom, top = np.minimum.reduce([a[1], b[1], c[1]]), np.maximum.reduce([a[1], b[1], c[1]])

        # A bin of outermost vertices bridges thin recesses. Instead intersect
        # each viewing ray with the triangles spanning its row and take the
        # nearest hit. All three scans cover this rectangle inside their cut edges.
        depth = np.empty(size)
        xs = np.linspace(-.245, .26, depth.shape[1])
        for row, y in enumerate(np.linspace(.055, .65, depth.shape[0])):
            hit = (bottom <= y) & (top >= y) & (det != 0)
            dx = xs[:, None] - a[0, hit]
            dy = y - a[1, hit]
            u = (dx * cy[hit] - dy * cx[hit]) / det[hit]
            v = (dy * bx[hit] - dx * by[hit]) / det[hit]
            z = a[2, hit] + u * bz[hit] + v * cz[hit]
            depth[row] = np.where((u >= 0) & (v >= 0) & (u + v <= 1), z, -np.inf).max(axis=1)
        if not np.isfinite(depth).all():
            raise ValueError(f"Unmeasured cliff surface in {mesh.name}.")

        # Remove the capture plane's tilt once, then fit the whole relief
        # between the outermost rib (0) and deepest cleft (255). No clipping.
        y, x = np.indices(depth.shape)
        plane = np.column_stack([x.ravel(), y.ravel(), np.ones(depth.size)])
        tilt = plane @ np.linalg.lstsq(plane, depth.ravel(), rcond=None)[0]
        relief = depth.ravel() - tilt
        return relief.reshape(size)

    def horizon(z, spacing):
        # Sine of the steepest sightline back along each column. Look up to
        # 1/8 of the scan away, excluding anything across the cropped edge.
        angle = np.full_like(z, -1.)
        for step in (1, 3, 8, 16, 32, 64):
            rise = z[:-step] - z[step:]
            angle[step:] = np.maximum(angle[step:], rise / np.hypot(rise, spacing * step))
        return angle

    def recess(z, span):
        spacing = span / (len(z) - 1)
        return .5 * (horizon(z, spacing) + horizon(z[::-1], spacing)[::-1])

    # Keep the shadow of narrow fissures before compressing the stone into
    # the playable rim. Opposed horizons cancel on a uniformly sloping plane.
    masks = []
    with output.open("wb") as stream:
        for source in sources:
            z = project(source, (48, 64))
            stream.write(np.rint(255 * (z.max() - z) / np.ptp(z)).astype(np.uint8).tobytes())
            face = project(source, (512, 512))
            masks.append(np.maximum(recess(face, .595), recess(face.T, .505).T))
    Image.fromarray(np.rint(255 * np.clip(np.stack(masks, axis=2), 0, 1)).astype(np.uint8)).save(joints)
