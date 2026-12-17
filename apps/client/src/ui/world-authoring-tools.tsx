import { useState } from 'react';
import type { EntityView, GameView, SurfacePoint } from '@open-legend/protocol';
import { post } from '../api';
import { Button, SelectField } from '../design-system/components';
import { CreationRecoveryModal, useCreationRequest } from './creation-request';
import { Diagnostics, Mind, type DiagnosticSelection } from './diagnostics';
import { FamilyEditor } from './family-editor';
import { PersonEditor, PersonMemoryEditor, WorldEventsEditor } from './god-tools';
import { ItemCreationModal } from './item-creation';
import { CreatePerson } from './create-person';
import { GodCharacterActions } from './god-character-actions';
import { InventionSettings } from './invention-settings';

type Editor = { kind: 'person' | 'memory' | 'events'; actor: string; opener: HTMLElement };

/** Privileged editors use the same permitted player view and mutation routes as
 * before. Opening these views does not acquire control or place anything.
 */
export function WorldAuthoringTools({
  view,
  connected,
  refresh,
}: {
  view: GameView;
  connected: boolean;
  refresh(): void;
}) {
  const [person, setPerson] = useState(view.player.id);
  const [editor, setEditor] = useState<Editor>();
  const [task, setTask] = useState<'people' | 'mind' | 'family' | 'intelligence' | 'inventions'>(
    'people',
  );
  const [intelligence, setIntelligence] = useState<DiagnosticSelection | null>(null);
  const [creatingItem, setCreatingItem] = useState(false);
  const [notice, setNotice] = useState('');
  const [spawn, setSpawn] = useState('');
  const [placement, setPlacement] = useState({
    x: String(view.player.position.x),
    y: String(view.player.position.y),
    z: String(view.player.position.z),
    surfaceId: view.player.supportSurfaceId ?? '',
  });
  const position = {
    ...placement,
    x: Number(placement.x),
    y: Number(placement.y),
    z: Number(placement.z),
  };
  const placementValid =
    [placement.x, placement.y, placement.z].every(
      (part) => part.trim() && Number.isFinite(Number(part)),
    ) && !!position.surfaceId.trim();
  const creation = useCreationRequest(view, connected);
  const tools = view.godTools;
  const people = [
    view.player,
    ...view.entities.filter(
      (entry) => (entry.kind === 'actor' || entry.kind === 'animal') && entry.id !== view.player.id,
    ),
  ];
  const actor = people.find((entry) => entry.id === person) ?? view.player;
  const destination = (point: SurfacePoint) =>
    `On ${point.surfaceId} at ${point.x}, ${point.y}, ${point.z}.`;
  function openEditor(kind: Editor['kind'], opener: HTMLElement) {
    setEditor({ kind, actor: actor.id, opener });
  }
  async function intervene(action: 'revive' | 'enable-cognition', target: EntityView) {
    try {
      const result = await post('/api/god/act', {
        action,
        targetId: target.id,
        ...(action === 'revive'
          ? { requestId: crypto.randomUUID(), expectedRevision: target.bodyRevision }
          : {}),
      });
      setNotice(result.message);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'The change could not be confirmed.');
    }
  }
  async function spawnObject() {
    if (!creation.enabled || !spawn || !placementValid) return;
    const result = await creation.create({
      kind: 'environment',
      body: { type: spawn, position },
      label: `Create ${tools?.spawnOptions.find((option) => option.id === spawn)?.label ?? spawn}`,
      destinationLabel: destination(position),
    });
    if (result) setNotice(result.message);
  }
  return (
    <div className="ol-creator-workspace">
      <div className="ol-creator-views" aria-label="Creator tools">
        <Button variant="quiet" aria-pressed={task === 'people'} onPress={() => setTask('people')}>
          People and objects
        </Button>
        {view.access?.canInspectMind && (
          <Button variant="quiet" aria-pressed={task === 'mind'} onPress={() => setTask('mind')}>
            Mind
          </Button>
        )}
        <Button variant="quiet" aria-pressed={task === 'family'} onPress={() => setTask('family')}>
          {tools?.familyLabel ?? 'Relationships'}
        </Button>
        <Button
          variant="quiet"
          aria-pressed={task === 'inventions'}
          onPress={() => setTask('inventions')}
        >
          Invention permissions
        </Button>
        {view.access?.canInspectIntelligence && (
          <Button
            variant="quiet"
            aria-pressed={task === 'intelligence'}
            onPress={() => setTask('intelligence')}
          >
            Intelligence
          </Button>
        )}
      </div>
      {task !== 'intelligence' && task !== 'inventions' && (
        <SelectField
          label="Person"
          value={actor.id}
          options={people.map(({ id, name }) => ({ id, label: name }))}
          onChange={setPerson}
        />
      )}
      {task === 'people' && (
        <>
          <div className="ol-creator-views">
            <button
              disabled={!connected}
              onClick={(event) => openEditor(tools ? 'person' : 'memory', event.currentTarget)}
            >
              Edit person
            </button>
            {tools && view.access?.canEditPersonMemory && (
              <button
                disabled={!connected}
                onClick={(event) => openEditor('memory', event.currentTarget)}
              >
                Edit memories
              </button>
            )}
            <button
              disabled={!connected}
              onClick={(event) => openEditor('events', event.currentTarget)}
            >
              Edit world events
            </button>
          </div>
          <CreatePerson view={view} current={connected} refresh={refresh} />
          {'kind' in actor && (
            <GodCharacterActions
              entity={actor}
              connected={connected}
              controls={{
                revive: (target) => intervene('revive', target),
                enableCognition: (target) => intervene('enable-cognition', target),
              }}
            />
          )}
          {tools ? (
            <>
              <fieldset className="ol-agent-console-toolbar">
                <legend>Placement</legend>
                {(['x', 'y', 'z', 'surfaceId'] as const).map((key) => (
                  <label key={key}>
                    {key === 'surfaceId' ? 'Surface ID' : key.toUpperCase()}{' '}
                    <input
                      type={key === 'surfaceId' ? 'text' : 'number'}
                      step="any"
                      value={placement[key]}
                      onChange={(event) =>
                        setPlacement({ ...placement, [key]: event.target.value })
                      }
                    />
                  </label>
                ))}
              </fieldset>
              <div className="ol-creator-views">
                <Button
                  disabled={!creation.enabled}
                  onPress={() => creation.openEntry() && setCreatingItem(true)}
                >
                  Create item for {actor.name}
                </Button>
                <SelectField
                  label="Object"
                  value={spawn}
                  options={tools.spawnOptions}
                  onChange={setSpawn}
                />
                <Button
                  disabled={!creation.enabled || !placementValid || !spawn}
                  onPress={() => void spawnObject()}
                >
                  Place object
                </Button>
              </div>
            </>
          ) : (
            <p>Object and appearance choices are unavailable on this host.</p>
          )}
          {notice && <p role="status">{notice}</p>}
        </>
      )}
      {task === 'mind' && (
        <Mind
          key={actor.id}
          actorId={actor.id}
          owned={actor.id === view.player.id}
          readOnly={!connected || !view.access?.controlling}
          canEditKnowledge={!!view.access?.canEditPersonMemory}
          readScope={view.access?.scope}
          memoryScope={JSON.stringify([view.access?.scope, view.historyEpoch])}
          evidenceEpoch={view.historyEpoch}
        />
      )}
      {task === 'family' && (
        <FamilyEditor
          key={actor.id}
          actorId={actor.id}
          title={tools?.familyLabel ?? 'Relationships'}
          close={() => setTask('people')}
        />
      )}
      {task === 'inventions' && <InventionSettings view={view} />}
      {task === 'intelligence' && (
        <Diagnostics
          worldId={view.worldId}
          selection={intelligence}
          onSelect={setIntelligence}
          visible={connected}
          readScope={view.access?.scope}
        />
      )}
      {editor?.kind === 'person' && (
        <PersonEditor
          actorId={editor.actor}
          opener={editor.opener}
          traits={tools?.traits ?? []}
          close={() => setEditor(undefined)}
          openWorldEvents={(opener) => openEditor('events', opener)}
        />
      )}
      {editor?.kind === 'memory' && (
        <PersonMemoryEditor
          actorId={editor.actor}
          opener={editor.opener}
          close={() => setEditor(undefined)}
        />
      )}
      {editor?.kind === 'events' && (
        <WorldEventsEditor opener={editor.opener} close={() => setEditor(undefined)} />
      )}
      {creation.visible ? (
        <CreationRecoveryModal
          recovery={creation}
          close={() => {
            creation.hide();
            setCreatingItem(false);
          }}
          resolved={(result) => {
            creation.hide();
            setCreatingItem(false);
            setNotice(result.message);
          }}
        />
      ) : creatingItem && tools ? (
        <ItemCreationModal
          options={tools.itemOptions}
          target={{ actorId: actor.id }}
          targetLabel={actor.name}
          enabled={creation.enabled}
          close={() => setCreatingItem(false)}
          create={(definitionId, quantity) =>
            creation.create({
              kind: 'item',
              body: { definitionId, quantity, destination: { actorId: actor.id } },
              label: `Create ${quantity} ${tools.itemOptions.find((option) => option.id === definitionId)?.label ?? definitionId}`,
              destinationLabel: `In ${actor.name}’s inventory.`,
            })
          }
        />
      ) : null}
    </div>
  );
}
