import { JadeGlass } from './jade-glass';
import {
  useId,
  useContext,
  type Ref,
  type RefObject,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent,
  type ReactNode,
} from 'react';
import {
  Button as AriaButton,
  Radio,
  RadioGroup,
  Toolbar,
  ComboBox,
  ComboBoxStateContext,
  Input,
  Label,
  Popover,
  ListBox,
  ListBoxItem,
  ListBoxLoadMoreItem,
  Collection,
  DialogTrigger,
  Focusable,
  type ButtonProps as AriaButtonProps,
} from 'react-aria-components';
import icons, { gildmossIcons, iconMetalDefinitions } from './icons/catalog';
import {
  LoadingDialog,
  LoadingIndicator,
  LoadingRegion,
  LoadingScope,
  useLoadingStatus,
} from './loading';
import { PointerTooltip } from './pointer-tooltip';
import { formatDisplayNumber } from '@open-legend/language';
import { placeReadingWindow } from './window-placement';
import { CrestButtonLabel, gildmossViewportInset } from './gildmoss-kit';
export { Toolbar };
/** The exact runtime catalog supplies these reviewed definitions once per document. */
export function IconDefinitions() {
  return (
    <svg
      className="ol-icon-definitions"
      aria-hidden="true"
      width="0"
      height="0"
      dangerouslySetInnerHTML={{ __html: iconMetalDefinitions.body }}
    />
  );
}
export function Icon({
  name,
  label,
  badge,
  size = 20,
  fallbackLabel,
}: {
  name: string;
  label?: string;
  badge?: string;
  size?: number;
  fallbackLabel?: string;
}) {
  const data = Object.hasOwn(icons, name) ? icons[name] : undefined;
  const gildmoss = Object.hasOwn(gildmossIcons, name) ? gildmossIcons[name] : undefined;
  const style = { '--ol-icon': `${size}px` } as CSSProperties;
  // Only the exact checksum-verified, reviewed icon catalog enters this sink.
  // Arbitrary asset SVG and generated names never become trusted markup.
  const glyph = data ? (
    <>
      <svg
        className="ol-icon"
        data-artwork={gildmoss ? 'shared' : undefined}
        viewBox={data.viewBox}
        aria-hidden="true"
        dangerouslySetInnerHTML={{ __html: data.body }}
      />
      {gildmoss && (
        <svg
          className="ol-icon"
          data-artwork="gildmoss"
          viewBox={gildmoss.viewBox}
          aria-hidden="true"
          dangerouslySetInnerHTML={{ __html: gildmoss.body }}
        />
      )}
    </>
  ) : (
    <span className="ol-sigil">
      <span>{(fallbackLabel ?? name.split('.').at(-1) ?? '?').charAt(0).toUpperCase()}</span>
    </span>
  );
  return (
    <span
      className="ol-icon-wrap"
      style={style}
      role={label ? 'img' : undefined}
      aria-hidden={label ? undefined : true}
      aria-label={label}
    >
      {glyph}
      {badge && (
        <span className="ol-icon-badge">
          <Icon name={badge} size={12} />
        </span>
      )}
    </span>
  );
}
export function Button({
  children,
  variant = 'secondary',
  size = 'md',
  icon,
  busy,
  disabled,
  ...props
}: Omit<AriaButtonProps, 'children'> & {
  children: ReactNode;
  ref?: Ref<HTMLButtonElement>;
  variant?: 'primary' | 'secondary' | 'quiet' | 'solid' | 'danger';
  size?: 'sm' | 'md';
  icon?: string;
  busy?: boolean;
  disabled?: boolean;
}) {
  const pending = !!(busy || props.isPending);
  const showBusy = useLoadingStatus(pending, typeof children === 'string' ? children : 'Working');
  return (
    <AriaButton
      {...props}
      className={`ol-btn ${typeof props.className === 'string' ? props.className : ''}`}
      data-variant={variant}
      data-size={size}
      data-busy={pending || undefined}
      data-show-busy={showBusy || undefined}
      isDisabled={disabled || busy || props.isDisabled}
      aria-busy={pending || undefined}
    >
      {icon && <Icon name={icon} size={16} />}
      <CrestButtonLabel>{children}</CrestButtonLabel>
      {showBusy && <span className="ol-spinner" aria-hidden="true" />}
    </AriaButton>
  );
}

/** Filters change the visible records; their pressed appearance differs from commands. */
export function FilterButton({
  selected,
  children,
  className = '',
  ...props
}: Omit<AriaButtonProps, 'children' | 'className'> & {
  selected: boolean;
  children: ReactNode;
  className?: string;
}) {
  return (
    <AriaButton {...props} className={`ol-filter-button ${className}`} aria-pressed={selected}>
      {children}
    </AriaButton>
  );
}

/** Optional tools stay anchored to their opener rather than moving it into a new row. */
export function DisclosurePopover({
  label,
  children,
  className = '',
  icon,
  contentClassName = '',
}: {
  label: string;
  children: ReactNode;
  className?: string;
  icon?: string;
  contentClassName?: string;
}) {
  return (
    <DialogTrigger>
      {icon ? (
        <AriaButton className={`ol-ibtn ol-disclosure-trigger ${className}`} aria-label={label}>
          <Icon name={icon} size={16} />
        </AriaButton>
      ) : (
        <Button size="sm" variant="quiet" className={`ol-disclosure-trigger ${className}`}>
          {label}
          <span className="ol-disclosure-chevron" aria-hidden="true" />
        </Button>
      )}
      <Popover className="ol-root ol-disclosure-popover" placement="bottom end" offset={8}>
        <JadeGlass identity={`disclosure:${label}`} />
        <LoadingDialog
          aria-label={label}
          className={`ol-portal-content ol-disclosure-content ${contentClassName}`}
        >
          {children}
        </LoadingDialog>
      </Popover>
    </DialogTrigger>
  );
}
export function IconButton({
  icon,
  label,
  onPress,
  pressed,
  disabled,
  variant = 'quiet',
  ...props
}: {
  icon: string;
  label: string;
  onPress?: () => void;
  pressed?: boolean;
  disabled?: boolean;
  id?: string;
  variant?: 'quiet' | 'secondary';
}) {
  return (
    <AriaButton
      {...props}
      className="ol-ibtn"
      data-variant={variant}
      aria-label={label}
      aria-pressed={pressed}
      isDisabled={disabled}
      onPress={onPress}
    >
      <Icon name={icon} />
    </AriaButton>
  );
}

export type SelectOption = {
  id: string;
  label: string;
  icon?: string;
  badge?: string;
  description?: string;
};

function SelectInputGroup({
  trigger,
  children,
  remote,
}: {
  trigger: RefObject<HTMLDivElement | null>;
  children: ReactNode;
  remote: boolean;
}) {
  const state = useContext(ComboBoxStateContext);
  return (
    <div
      className="ol-select-trigger"
      ref={trigger}
      onFocusCapture={(event) => {
        if (remote && !state?.isFocused && event.target instanceof HTMLInputElement)
          state?.open(null, 'focus');
      }}
      onChangeCapture={(event) => {
        if (remote && event.target instanceof HTMLInputElement) state?.open(null, 'input');
      }}
      onKeyDownCapture={(event) => {
        // Close this picker only; its caller owns query restoration. Do not let
        // the same Escape also dismiss the parent dialog.
        if (event.key === 'Escape' && !event.nativeEvent.isComposing && state?.isOpen) {
          event.preventDefault();
          event.stopPropagation();
          state.close();
        }
      }}
    >
      {children}
    </div>
  );
}

export function SelectField({
  label,
  value,
  options,
  onChange,
  autoFocus,
  placeholder = 'Search quick actions…',
  placement = 'top start',
  inputValue,
  onInputChange,
  onLoadMore,
  loading = false,
  disabled = false,
  toggleLabel,
  disabledKeys,
  onOpenChange,
  triggerArtwork,
}: {
  label: string;
  value?: string | null;
  options: SelectOption[];
  onChange(value: string): void;
  autoFocus?: boolean;
  placeholder?: string;
  placement?: 'top start' | 'bottom start';
  /** Server-searched mode: the caller owns the text and supplies already-matched options. */
  inputValue?: string;
  onInputChange?(value: string): void;
  onLoadMore?(): void;
  loading?: boolean;
  disabled?: boolean;
  toggleLabel?: string;
  disabledKeys?: string[];
  onOpenChange?(open: boolean): void;
  /** A permitted portrait or illustration can identify the current choice. */
  triggerArtwork?: ReactNode;
}) {
  const trigger = useRef<HTMLDivElement>(null);
  const [popupWidth, setPopupWidth] = useState<number>();
  useLayoutEffect(() => {
    const element = trigger.current;
    if (!element) return;
    const resize = () => setPopupWidth(element.getBoundingClientRect().width);
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  const remote = !!onInputChange;
  const option = (option: SelectOption) => (
    <ListBoxItem className="ol-select-option" id={option.id} textValue={option.label}>
      {option.icon ? <Icon name={option.icon} badge={option.badge} size={18} /> : <span />}
      <span>
        <strong>{option.label}</strong>
        {option.description && (
          <small className="ol-option-description">{option.description}</small>
        )}
      </span>
      <Icon name="ui.check" size={16} />
    </ListBoxItem>
  );
  return (
    <ComboBox<SelectOption>
      className="ol-select"
      isDisabled={disabled}
      selectedKey={value}
      onSelectionChange={(key) => key !== null && onChange(String(key))}
      // Remote callers also change text when restoring a selected label or dismissing
      // a search. Open on actual input interaction, not those controlled updates.
      menuTrigger={remote ? 'manual' : 'focus'}
      onOpenChange={onOpenChange}
      disabledKeys={disabledKeys}
      {...(remote
        ? { items: options, inputValue, onInputChange, allowsEmptyCollection: true }
        : {
            defaultItems: options,
            defaultFilter: (text: string, query: string) =>
              query
                .normalize('NFKC')
                .toLocaleLowerCase()
                .trim()
                .split(/\s+/)
                .filter(Boolean)
                .every((word) => text.normalize('NFKC').toLocaleLowerCase().includes(word)),
          })}
    >
      <Label className="ol-select-label">{label}</Label>
      <SelectInputGroup trigger={trigger} remote={remote}>
        {triggerArtwork ?? <Icon name="ui.search" size={16} />}
        <Input
          className="ol-select-input ol-field-editor"
          autoFocus={autoFocus}
          placeholder={placeholder}
        />
        <AriaButton
          className="ol-select-toggle"
          aria-label={toggleLabel ?? `Show ${label.toLowerCase()} actions`}
        >
          <span className="ol-select-chevron" aria-hidden="true" />
        </AriaButton>
      </SelectInputGroup>
      <Popover
        className="ol-root ol-select-popover"
        triggerRef={trigger}
        placement={placement}
        style={{ width: popupWidth }}
      >
        <JadeGlass identity={`select:${label}`} />
        <LoadingRegion>
          <ListBox<SelectOption>
            className="ol-select-list ol-portal-content"
            renderEmptyState={() => (
              <div className="ol-select-empty">
                {loading ? <LoadingIndicator active label="Searching choices" /> : 'No matches.'}
              </div>
            )}
          >
            {remote ? (
              <>
                <Collection items={options}>{option}</Collection>
                {(onLoadMore || (loading && options.length > 0)) && (
                  <ListBoxLoadMoreItem
                    className="ol-select-more"
                    onLoadMore={onLoadMore}
                    isLoading={loading}
                  >
                    <LoadingIndicator active={loading} label="Loading more choices" />
                  </ListBoxLoadMoreItem>
                )}
              </>
            ) : (
              option
            )}
          </ListBox>
        </LoadingRegion>
      </Popover>
    </ComboBox>
  );
}
export function Launcher({
  id,
  icon,
  label,
  open,
  side = 'left',
  shortcut,
  onPress,
}: {
  id?: string;
  icon: string;
  label: string;
  open: boolean;
  side?: string;
  shortcut?: string;
  onPress(): void;
}) {
  return (
    <div className="ol-launcher-wrap" data-side={side}>
      <TextTooltip text={`${label}${shortcut ? ` — ${shortcut}` : ''}`}>
        <AriaButton
          id={id}
          className="ol-launcher"
          aria-label={label}
          aria-expanded={open}
          aria-keyshortcuts={shortcut}
          onPress={onPress}
        >
          <Icon name={icon} size={24} />
        </AriaButton>
      </TextTooltip>
    </div>
  );
}
/** Only symbolic styles and text cross this boundary; definitions cannot supply CSS. */
export function Condition({
  attributes,
  valueText,
  fieldErrors,
  onTextChange,
  showCondition = false,
}: {
  attributes: Omit<import('@open-legend/protocol').AttributeView, 'version' | 'revision'>[];
  valueText?: Record<string, string>;
  fieldErrors?: Record<string, string>;
  onTextChange?(id: string, value: string): void;
  /** The character sheet has room for the same permitted state beside the need. */
  showCondition?: boolean;
}) {
  const errorId = useId();
  return (
    <div className="ol-condition">
      {attributes.map((attribute) => {
        const { id, name, value, min, max, unit, presentation } = attribute;
        if (
          attribute.status !== 'known' ||
          typeof value !== 'number' ||
          attribute.display !== 'meter' ||
          !Number.isFinite(value) ||
          min === undefined ||
          max === undefined ||
          !Number.isFinite(min) ||
          !Number.isFinite(max) ||
          min >= max ||
          typeof unit !== 'string'
        )
          return (
            <div className="ol-meter ol-meter-text" key={id}>
              <span className="ol-meter-label">
                <MechanicTerm label={name} explanation={attribute.meaning} />
              </span>
              <span>
                {attribute.status === 'unknown'
                  ? 'Unknown'
                  : attribute.display === 'category'
                    ? value
                    : 'Unavailable'}
              </span>
            </div>
          );
        const percentage = Math.max(0, Math.min(100, ((value - min) / (max - min)) * 100));
        const critical = !!attribute.critical;
        // Definitions select symbols, never arbitrary CSS or executable artwork.
        const colors: Record<string, string> = {
          'meter.health': 'health',
          'meter.food': 'food',
          'meter.energy': 'energy',
          accent: 'accent',
          'ink-muted': 'ink-muted',
        };
        const color = Object.hasOwn(colors, presentation.color)
          ? colors[presentation.color]
          : 'accent';
        const fieldError = fieldErrors?.[id];
        const fieldErrorId = `${errorId}-${id}`;
        const formatValue = (amount: number) =>
          `${formatDisplayNumber(amount, { integer: attribute.bodyHealth || max >= 100 })}${unit ? ` ${unit}` : ''}`;
        const display = formatValue(value);
        const help = (
          <div className="ol-condition-help">
            <div className="ol-condition-help-heading">
              <strong>{name}</strong>
              <span>{display}</span>
            </div>
            <div className="ol-condition-help-range">
              Range: {formatValue(min)} to {formatValue(max)}
            </div>
            {attribute.condition && (
              <div className="ol-condition-help-state">{attribute.condition}</div>
            )}
            {attribute.meaning && (
              <div className="ol-condition-help-meaning">{attribute.meaning}</div>
            )}
          </div>
        );
        const row = (
          <div
            className="ol-meter"
            key={id}
            role={onTextChange ? undefined : 'meter'}
            aria-label={onTextChange ? undefined : name}
            aria-valuemin={onTextChange ? undefined : min}
            aria-valuemax={onTextChange ? undefined : max}
            aria-valuenow={onTextChange ? undefined : value}
            aria-valuetext={
              onTextChange ? undefined : [display, attribute.condition].filter(Boolean).join(', ')
            }
            data-critical={critical || undefined}
            style={
              { '--c': `var(--${critical ? 'danger' : color})`, '--v': percentage } as CSSProperties
            }
          >
            <Icon name={presentation.icon} fallbackLabel={name} />
            <span className="ol-meter-label">
              {onTextChange ? (
                <PointerTooltip content={help} className="ol-condition-tooltip">
                  <AriaButton className="ol-mechanic-term" aria-label={`About ${name}`}>
                    {name}
                  </AriaButton>
                </PointerTooltip>
              ) : (
                name
              )}
            </span>
            {showCondition && <span className="ol-meter-state">{attribute.condition}</span>}
            <span className="ol-meter-track" aria-hidden="true">
              <span className="ol-meter-fill" />
            </span>
            {onTextChange ? (
              <span className="ol-meter-value ol-meter-editable">
                <input
                  aria-label={name}
                  type="number"
                  min={min}
                  max={max}
                  step="any"
                  value={valueText?.[id] ?? String(value)}
                  aria-invalid={!!fieldError || undefined}
                  aria-describedby={fieldError ? fieldErrorId : undefined}
                  onChange={(event) => onTextChange(id, event.currentTarget.value)}
                />
                {unit}
              </span>
            ) : (
              <span className="ol-meter-value">{display}</span>
            )}
            {fieldError && (
              <span className="ol-condition-description ol-error" id={fieldErrorId}>
                {fieldError}
              </span>
            )}
          </div>
        );
        // The entire read-only meter owns hover/focus. Editors retain native
        // inputs beside their help button, never nested in another control.
        return onTextChange ? (
          row
        ) : (
          <PointerTooltip key={id} content={help} className="ol-condition-tooltip">
            <Focusable>{row}</Focusable>
          </PointerTooltip>
        );
      })}
    </div>
  );
}
export function Panel({
  title,
  titleArtwork,
  titleDetails,
  onClose,
  onBack,
  backLabel,
  children,
  footer,
  tabs,
  wide,
  id,
  hidden,
  draggable = false,
  avoidOverlap = false,
  placementBounds,
  resizable = false,
  workspace,
}: {
  title: string;
  titleArtwork?: ReactNode;
  titleDetails?: ReactNode;
  onClose(): void;
  onBack?: () => void;
  backLabel?: string;
  children: ReactNode;
  footer?: ReactNode;
  tabs?: ReactNode;
  wide?: boolean;
  id?: string;
  hidden?: boolean;
  draggable?: boolean;
  avoidOverlap?: boolean;
  /** A layout-owned available region, shared by initial fit and manual drag. */
  placementBounds?: HTMLElement | null;
  resizable?: boolean;
  workspace?: { expanded: boolean; width: number; onToggle(): void };
}) {
  const titleId = useId();
  const panelElement = useRef<HTMLElement>(null);
  const body = useRef<HTMLDivElement>(null),
    listScroll = useRef(0);
  const [offset, setOffset] = useState({ x: 0, y: 0 });
  const placed = useRef(false);
  const drag = useRef<
    | {
        pointerX: number;
        pointerY: number;
        offsetX: number;
        offsetY: number;
        left: number;
        top: number;
        width: number;
        height: number;
        scale: number;
        inset: number;
        viewport: { left: number; top: number; width: number; height: number };
      }
    | undefined
  >(undefined);
  const viewport = () => {
    const bounds = placementBounds?.getBoundingClientRect();
    const left = Math.max(0, bounds?.left ?? 0);
    const top = Math.max(0, bounds?.top ?? 0);
    return {
      left,
      top,
      width: Math.min(innerWidth, bounds?.right ?? innerWidth) - left,
      height: Math.min(innerHeight, bounds?.bottom ?? innerHeight) - top,
    };
  };
  const detail = !!onBack;
  useLayoutEffect(() => {
    panelElement.current?.dispatchEvent(new Event('ol-panel-moved', { bubbles: true }));
  }, [offset]);
  useLayoutEffect(() => {
    const element = body.current;
    if (!element) return;
    element.scrollTop = detail ? 0 : listScroll.current;
    return () => {
      if (!detail) listScroll.current = element.scrollTop;
    };
  }, [detail]);
  useLayoutEffect(() => {
    if (!draggable) {
      placed.current = false;
      // A floating panel becoming a narrow sheet must drop its desktop offset.
      setOffset((previous) => (previous.x || previous.y ? { x: 0, y: 0 } : previous));
      return;
    }
    if (hidden) return;
    const panel = panelElement.current;
    if (!panel) return;
    const keepHeaderReachable = () => {
      if (panel.closest('[hidden]')) return;
      if (panel.closest('[data-narrow="true"]')) {
        setOffset((previous) => (previous.x || previous.y ? { x: 0, y: 0 } : previous));
        return;
      }
      const bounds = panel.getBoundingClientRect();
      const scale = bounds.width / panel.offsetWidth || 1;
      const available = viewport();
      const inset = gildmossViewportInset(panel, 8);
      // The layout can reserve measured HUD utilities below a floating window.
      // ResizeObserver already follows that region; no extra geometry loop is needed.
      drag.current = undefined;
      let left = Math.max(
        available.left + inset,
        Math.min(available.left + available.width - bounds.width - inset, bounds.left),
      );
      let top = Math.max(
        available.top + inset,
        Math.min(available.top + available.height - bounds.height - inset, bounds.top),
      );
      if (avoidOverlap && !placed.current && bounds.width && bounds.height) {
        placed.current = true;
        // Entry animation translates the surface without changing its final
        // layout. Place the final rectangle, not an intermediate animation frame.
        const transform = getComputedStyle(panel).transform;
        const motion = new DOMMatrixReadOnly(transform === 'none' ? undefined : transform);
        const preferred = {
          left: bounds.left - motion.m41 * scale,
          top: bounds.top - motion.m42 * scale,
          width: bounds.width,
          height: bounds.height,
        };
        const root = panel.closest('.ol-hud');
        const occupied = [
          ...(root?.querySelectorAll<HTMLElement>(
            '.ol-inspector-slot > .ol-panel, .ol-bag-window-slot > .ol-panel, .ol-dock > .ol-panel-slot:not([hidden]) > .ol-panel',
          ) ?? []),
        ]
          .filter((other) => other !== panel && !other.closest('[hidden]'))
          .map((other) => other.getBoundingClientRect())
          .filter((other) => other.width && other.height);
        ({ left, top } = placeReadingWindow(
          preferred,
          available,
          occupied,
          gildmossViewportInset(panel, 8 * scale),
          16 * scale,
        ));
        left += bounds.left - preferred.left;
        top += bounds.top - preferred.top;
      }
      const dx = left - bounds.left;
      const dy = top - bounds.top;
      if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) return;
      const [renderedX, renderedY] = panel.style.translate.split(' ').map(Number.parseFloat);
      setOffset({ x: (renderedX || 0) + dx / scale, y: (renderedY || 0) + dy / scale });
    };
    keepHeaderReachable();
    const observer = new ResizeObserver(keepHeaderReachable);
    observer.observe(panel);
    // Refitting open panels can move this panel's anchor without resizing it.
    // Recheck after its dock changes too, rather than retaining an obsolete clamp.
    const dock = placementBounds ?? panel.closest('.ol-dock, .ol-inspectors');
    if (dock) observer.observe(dock);
    window.addEventListener('resize', keepHeaderReachable);
    return () => {
      observer.disconnect();
      window.removeEventListener('resize', keepHeaderReachable);
    };
  }, [draggable, hidden, avoidOverlap, placementBounds, workspace?.expanded, workspace?.width]);
  const startDrag = (event: PointerEvent<HTMLElement>) => {
    if (
      !draggable ||
      event.button !== 0 ||
      !event.isPrimary ||
      (event.target as HTMLElement).closest(
        'button, a, input, textarea, select, summary, [role="button"]',
      )
    )
      return;
    const panel = event.currentTarget.closest<HTMLElement>('.ol-panel');
    if (!panel) return;
    const bounds = panel.getBoundingClientRect();
    drag.current = {
      pointerX: event.clientX,
      pointerY: event.clientY,
      offsetX: offset.x,
      offsetY: offset.y,
      left: bounds.left,
      top: bounds.top,
      width: bounds.width,
      height: bounds.height,
      scale: bounds.width / panel.offsetWidth || 1,
      inset: gildmossViewportInset(panel, 8),
      viewport: viewport(),
    };
    event.currentTarget.setPointerCapture(event.pointerId);
  };
  const moveDrag = (event: PointerEvent<HTMLElement>) => {
    const active = drag.current;
    if (!active) return;
    const available = active.viewport;
    const dx = Math.max(
      available.left + active.inset - active.left,
      Math.min(
        available.left + available.width - active.width - active.inset - active.left,
        event.clientX - active.pointerX,
      ),
    );
    const dy = Math.max(
      available.top + active.inset - active.top,
      Math.min(
        Math.max(
          available.top + active.inset,
          available.top + available.height - active.height - active.inset,
        ) - active.top,
        event.clientY - active.pointerY,
      ),
    );
    setOffset({ x: active.offsetX + dx / active.scale, y: active.offsetY + dy / active.scale });
  };
  return (
    <section
      ref={panelElement}
      tabIndex={-1}
      id={id}
      className="ol-panel"
      data-wide={wide || undefined}
      role="region"
      aria-labelledby={titleId}
      hidden={hidden}
      data-draggable={draggable || undefined}
      data-resizable={resizable || undefined}
      data-workspace={workspace?.expanded || undefined}
      style={
        {
          translate: draggable ? `${offset.x}px ${offset.y}px` : undefined,
          ...(workspace?.expanded ? { '--workspace-width': `${workspace.width}px` } : {}),
        } as CSSProperties
      }
    >
      <JadeGlass identity={`panel:${id ?? title}`} />
      <LoadingScope region={panelElement}>
        <header
          className="ol-panel-head"
          onPointerDown={startDrag}
          onPointerMove={moveDrag}
          onPointerUp={() => (drag.current = undefined)}
          onPointerCancel={() => (drag.current = undefined)}
          onLostPointerCapture={() => (drag.current = undefined)}
        >
          <div className="ol-panel-heading">
            {titleArtwork}
            <div className="ol-panel-heading-copy">
              {onBack && (
                <Button
                  aria-label={`Back to ${backLabel ?? 'list'}`}
                  variant="quiet"
                  size="sm"
                  icon="ui.back"
                  onPress={onBack}
                >
                  {backLabel ?? 'Back'}
                </Button>
              )}
              <h2 id={titleId} className="ol-panel-title ol-heading">
                {title}
              </h2>
              {titleDetails}
            </div>
          </div>
          <div className="ol-panel-tools">
            {workspace && (
              <Button
                className="ol-panel-expand"
                size="sm"
                variant="quiet"
                onPress={workspace.onToggle}
              >
                {workspace.expanded ? 'Compact workspace' : 'Expand workspace'}
              </Button>
            )}
            <IconButton icon="ui.close" label={`Hide ${title} panel`} onPress={onClose} />
          </div>
        </header>
        {tabs}
        <div ref={body} className="ol-panel-body">
          {children}
        </div>
        {footer && <footer className="ol-panel-foot">{footer}</footer>}
      </LoadingScope>
    </section>
  );
}
export function Section({
  title,
  children,
  count,
}: {
  title: string;
  children: ReactNode;
  count?: number;
}) {
  return (
    <section className="ol-sheet-section">
      <div className="ol-section-head">
        <h3 className="ol-eyebrow">{title}</h3>
        {count !== undefined && <span className="ol-caption">{count}</span>}
      </div>
      {children}
    </section>
  );
}
export function Tag({ children, tone = 'neutral' }: { children: ReactNode; tone?: string }) {
  return (
    <span className="ol-tag" data-tone={tone}>
      {children}
    </span>
  );
}
export function EntityRow({
  name,
  meta,
  icon,
  count,
  selected,
  onPress,
}: {
  name: string;
  meta?: string;
  icon: string;
  count?: number;
  selected?: boolean;
  onPress(): void;
}) {
  return (
    <AriaButton className="ol-row" data-selected={selected || undefined} onPress={onPress}>
      <span className="ol-row-icon">
        <Icon name={icon} fallbackLabel={name} size={24} />
      </span>
      <span className="ol-row-text">
        <span className="ol-row-title">{name}</span>
        {meta && <span className="ol-row-meta">{meta}</span>}
      </span>
      {count !== undefined && <span className="ol-row-count">{formatDisplayNumber(count)}</span>}
    </AriaButton>
  );
}
export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="ol-empty">
      <Icon name="ui.star" size={40} />
      <h3 className="ol-narrative">{title}</h3>
      <div className="ol-meta">{children}</div>
    </div>
  );
}
/** Short and rich explanations share pointer placement and readable surfaces. */
export function TextTooltip({ children, text }: { children: ReactNode; text?: string | null }) {
  return (
    <PointerTooltip content={text} className="ol-text-tooltip" disabled={!text}>
      {children}
    </PointerTooltip>
  );
}

export function Explanation({
  children,
  title,
  text,
  facts,
}: {
  children: ReactNode;
  title: string;
  text?: string;
  facts?: Array<[string, string]>;
}) {
  return (
    <PointerTooltip
      className="ol-tip"
      content={
        <>
          <b>{title}</b>
          {text && <div className="ol-prose">{text}</div>}
          {!!facts?.length && (
            <dl>
              {facts.map(([key, value]) => (
                <div className="ol-fact" key={key}>
                  <dt>{key}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          )}
        </>
      }
    >
      {children}
    </PointerTooltip>
  );
}
export function SegmentedControl({
  label,
  options,
  value,
  onChange,
  disabled,
}: {
  label: string;
  options: Array<{ value: string; label: string }>;
  value: string;
  onChange(value: string): void;
  disabled?: boolean;
}) {
  return (
    <RadioGroup
      className="ol-seg"
      aria-label={label}
      orientation="horizontal"
      value={value}
      onChange={onChange}
      isDisabled={disabled}
    >
      {options.map((o) => (
        <Radio key={o.value} className="ol-radio" value={o.value}>
          {o.label}
        </Radio>
      ))}
    </RadioGroup>
  );
}
export function symbol(id: string): string {
  const native: Record<string, string> = {
    move: 'action.walk',
    prepare: 'action.craft',
    harvest: 'action.gather',
    cook: 'action.fire',
    'tend-fire': 'action.fire',
    handover: 'ui.inventory',
    equip: 'ui.inventory',
    pickup: 'ui.inventory',
    drop: 'ui.inventory',
    'item-pile': 'ui.inventory',
    cancel: 'ui.close',
    recover: 'meter.health',
    teach: 'action.talk',
    'status-effect': 'ui.cognition',
  };
  return (
    (Object.hasOwn(native, id) ? native[id] : undefined) ??
    (Object.hasOwn(icons, id) ? id : `action.${id}`)
  );
}

/** One explanation surface for world-authored mechanics, in events, meters and inspectors. */
export function MechanicTerm({
  label,
  explanation,
  children,
}: {
  label: string;
  explanation?: string | null;
  children?: ReactNode;
}) {
  if (!explanation) return <>{children ?? label}</>;
  return (
    <TextTooltip text={explanation}>
      <AriaButton className="ol-mechanic-term" aria-label={`${label}: ${explanation}`}>
        {children ?? label}
      </AriaButton>
    </TextTooltip>
  );
}
