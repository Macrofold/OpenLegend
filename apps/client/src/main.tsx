import { JadeGlass, configureJadeGlass } from './design-system/jade-glass';
import { MapWorkspace } from './ui/map-workspace';
import {
  DaylightDial,
  ConditionStatuses,
  GildmossHotbar,
  GameSeal,
  MainPanelTabs,
  type MainDestination,
} from './ui/gildmoss-hud';
import { isTheme } from './design-system/themes';
import {
  ItemTrade,
  itemTradeTitle,
  TradeCommandStatus,
  type TradeNegotiationTarget,
} from './ui/item-trade';
import { CharacterPanel, characterPanelGeometry, useCharacterPanelArt } from './ui/character-panel';
import { gildmossKitReady } from './design-system/gildmoss-kit';
import {
  isUiScalePreference,
  resolveUiScale,
  type UiScalePreference,
} from './design-system/ui-scale';
import { useInventoryCommand } from './ui/use-inventory-command';
import { inventoryCommandKey } from './inventory-command-record';
import { browserSubscription } from './browser-network';
import type { Subscription } from '@open-legend/network';
import { sunlightAtHour } from './sunlight';
import { namePhrase } from '@open-legend/language';
import { WorldComposer, type WorldIntent } from './ui/world-composer';
import { NearbyEntities } from './ui/nearby-entities';
import { AimControls } from './ui/aim-controls';
import { useActionExecution } from './ui/action-execution';
import { AttackControls, AttackReticle } from './ui/attack-controls';
import {
  DEFAULT_ACTION_INPUT,
  isActionInputPreferences,
  type ActionInputPreferences,
} from './ui/action-input';
import { modalOwnsInput, uiOwnsShortcut } from './ui/keyboard';
import { Construction } from './ui/construction';
import { FamilyEditor } from './ui/family-editor';
import { WorldEvents } from './ui/world-events';
import { GameSavesPanel } from './ui/game-saves';
import { AssetReleaseControl } from './ui/asset-release-control';
import { Portrait } from './design-system/portrait';
import { NicknameEditor } from './ui/nickname-editor';
import { iconCatalogReady } from './design-system/icons/catalog';
import { OperationsConsole } from './ui/operations-console';
import { EntryScreen, type EntryStatus } from './ui/entry-screen';
import { EntryNotice } from './ui/entry-notice';
import { MaintenanceNotice } from './ui/maintenance-notice';
import { TabResumeDialog } from './ui/tab-resume';
import { LethalAttackDialog } from './ui/lethal-attack-dialog';
import { DeathNotice } from './ui/death-notice';
import { useTabControl, type TabControl } from './tab-control';
import { Narrator } from './ui/history';
import { Journal } from './ui/journal';
import { Settings } from './ui/settings';
import { usePlayerProfile } from './player-profile';
import { usePlayerAiUsage } from './player-ai-usage';
import { createRoot } from 'react-dom/client';
import { Dialog, Modal, ModalOverlay } from 'react-aria-components';
import { WorldClockProvider } from './ui/event-time';
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
} from 'react';
import type {
  ActionOption,
  ActionCatalogue,
  ActionContext,
  ApiResult,
  CatalogueAction,
  EntityView,
  GamePatch,
  GameView,
} from '@open-legend/protocol';
import {
  AccessError,
  SignInRequiredError,
  CharacterlessError,
  WorldLoadingError,
  WorldCreationHostError,
  clearAccess,
  acceptAccess,
  commandRecoveryOwner,
  invalidateStreamAccess,
  eventsUrl,
  applyGamePatch,
  getState,
  post,
  setWorldPaused,
  startPresence,
  logOut,
} from './api';
import type { CommandRequestIdentity } from './command-request';
import { playerEntity } from './entity-view';
import { createWorldRenderer } from './scene';
import type {
  ScreenRect,
  WorldRenderer,
  ShadowQuality,
  SceneLoadProgress,
  ConstructionPlacement,
} from './world-renderer';
import { observeHudLayout } from './ui/hud-layout';
import { WorldHover } from './ui/world-hover';
import { CaptionGapNotice, useMissedCaptions } from './ui/caption-gap-notice';
import { captionScope } from './speech-captions';
import { CameraControls } from './ui/camera-controls';
import { FpsCounter } from './ui/fps-counter';
import { usePrimaryAction } from './ui/primary-action';
import { CurrentWork } from './ui/current-work';
import { AiConnectionNotice, EvasionCooldown } from './ui/hud-status';
import type { CameraState } from './world-camera';
import {
  Button,
  IconDefinitions,
  Condition,
  EmptyState,
  Icon,
  Tag,
  TextTooltip,
  IconButton,
  Launcher,
  Panel,
  Section,
  SelectField,
  SegmentedControl,
  Toolbar,
} from './design-system/components';
import { ItemCreationModal, type ItemCreationTarget } from './ui/item-creation';
import { CreationRecoveryModal, useCreationRequest } from './ui/creation-request';
import { ActionPicker, type PickerContext } from './ui/action-picker';
import {
  PersonCreationModal,
  PersonEditor,
  PersonMemoryEditor,
  WorldEventsEditor,
  type PersonDraft,
} from './ui/god-tools';
import { WorldAgent } from './ui/world-agent';
import { WorldInspection } from './ui/world-inspection';
import { EventTime } from './ui/event-time';
import { AiSettings, Character, Crafting, EntityDetail, Inventory } from './ui/panels';
import { CampActivity, type ActivityEntry } from './ui/camp-activity';
import { WorkBatches, type WorkBatchEntry } from './ui/work-batches';
import { ContainerOpening, useContainerOpening } from './ui/container-opening';
import { Diagnostics, Mind, type DiagnosticSelection } from './ui/diagnostics';
import { usePreference } from './preferences';
import './design-system/tokens/tokens.css';
import './design-system/components.css';
import './design-system/layout.css';

type PanelId =
  | 'trade'
  | 'map'
  | 'skills'
  | 'time'
  | 'inventory'
  | 'crafting'
  | 'activity'
  | 'character'
  | 'agent'
  | 'world-editor'
  | 'world-inspection'
  | 'building'
  | 'game'
  | 'checkpoints'
  | 'nearby'
  | 'journal'
  | 'events'
  | 'ai'
  | 'intelligence'
  | 'help'
  | 'mind';
const panelInfo: Record<PanelId, { title: string; side: 'left' | 'right'; wide?: boolean }> = {
  trade: { title: 'Trade', side: 'right', wide: true },
  map: { title: 'Map', side: 'left', wide: true },
  skills: { title: 'Skills', side: 'left', wide: true },
  time: { title: 'Time', side: 'right' },
  inventory: { title: 'Inventory', side: 'left' },
  crafting: { title: 'Crafting', side: 'left' },
  building: { title: 'Build', side: 'left' },
  'world-editor': { title: 'World Agent', side: 'right', wide: true },
  'world-inspection': { title: 'Inspect world', side: 'right', wide: true },
  activity: { title: 'Current task', side: 'left', wide: true },
  character: { title: 'Character', side: 'left' },
  agent: { title: 'Invention', side: 'right', wide: true },
  game: { title: 'Game', side: 'right' },
  checkpoints: { title: 'Checkpoints', side: 'right', wide: true },
  nearby: { title: 'In view', side: 'right' },
  journal: { title: 'Journal', side: 'left', wide: true },
  events: { title: 'Events', side: 'left', wide: true },
  ai: { title: 'Intelligence & allowance', side: 'right' },
  intelligence: { title: 'Intelligence', side: 'right', wide: true },
  help: { title: 'Settings & help', side: 'right', wide: true },
  mind: { title: 'Private mind', side: 'right', wide: true },
};
type GodEditorWindow =
  | {
      id: string;
      type: 'person' | 'person-memory';
      actorId: string;
      opener: HTMLElement;
      scope?: string;
    }
  | { id: string; type: 'world-events'; opener: HTMLElement }
  | { id: string; type: 'family'; actorId: string };
const mainWorkspaces: PanelId[] = [
  'character',
  'inventory',
  'skills',
  'journal',
  'events',
  'map',
  'crafting',
  'agent',
];
const centeredWorkspaces: PanelId[] = [...mainWorkspaces, 'trade', 'world-editor'];
function mainDestination(id: PanelId): MainDestination {
  return id === 'inventory'
    ? 'character'
    : id === 'events'
      ? 'journal'
      : id === 'agent'
        ? 'crafting'
        : mainWorkspaces.includes(id)
          ? (id as MainDestination)
          : 'character';
}
function taskScope(view: GameView) {
  return JSON.stringify([
    view.access?.privateDraftScope,
    view.worldId,
    view.saveTimeline,
    view.player.id,
  ]);
}
function sceneLoadOwner(view: GameView) {
  return JSON.stringify([
    view.worldId,
    view.saveTimeline,
    view.access?.scope,
    view.access?.privateDraftScope,
    view.player.id,
    view.presentationRelease,
  ]);
}
function nearbyIdentity(view: GameView) {
  return JSON.stringify([
    view.worldId,
    view.player.id,
    view.saveTimeline,
    view.access?.scope,
    view.access?.controlGeneration,
    view.historyEpoch,
  ]);
}
function equippedTargetIdentity(view: GameView) {
  // A held-item gesture survives ordinary movement, but never a changed item,
  // private viewing identity or ability to act. Native execution checks afresh.
  return JSON.stringify([
    view.worldId,
    view.player.id,
    view.access?.scope,
    view.access?.controlGeneration,
    view.saveTimeline,
    view.historyEpoch,
    view.player.inventoryRevision,
    view.player.equippedTargetItem?.id,
    view.player.alive,
    view.player.participation,
    view.player.statusEffects,
    view.clock.paused,
  ]);
}
function App({
  resetApplication,
  onCharacterless,
  entryFailure,
  authenticationRejected,
  tab,
}: {
  resetApplication: () => void;
  onCharacterless: () => void;
  entryFailure?: 'signed-out' | 'forbidden';
  authenticationRejected: (failure: 'signed-out' | 'forbidden') => void;
  tab: TabControl;
}) {
  const blockedEntry = useRef(entryFailure);
  const [view, setView] = useState<GameView | null>(null),
    [transportReady, setConnected] = useState(false),
    [entryStatus, setEntryStatus] = useState<EntryStatus>({ kind: entryFailure ?? 'loading' }),
    [sceneError, setSceneError] = useState(''),
    [sceneCreated, setSceneCreated] = useState(false),
    [sceneCanvasRevision, setSceneCanvasRevision] = useState(0),
    [notice, setNotice] = useState('');
  const [sceneLoad, setSceneLoad] = useState<{
    owner: string;
    progress: SceneLoadProgress;
  } | null>(null);
  const rendererViewOwner = useRef('');
  const [conditionPolicyRevision, setConditionPolicyRevision] = useState(0);
  const [inspectors, setInspectors] = useState<{ id: string; slot: number }[]>([]);
  const [activeInspector, setActiveInspector] = useState<string | null>(null);
  const [bagWindowHost, setBagWindowHost] = useState<HTMLDivElement | null>(null);
  const [bagSheetVisible, setBagSheetVisible] = useState(false);
  const [worldIntent, setWorldIntent] = useState<(WorldIntent & { owner: string }) | null>(null);
  const [speechPreferenceNotice, setSpeechPreferenceNotice] = useState<{
    scope: string;
    targetId: string;
    message: string;
  } | null>(null);
  const speechPreferenceRequest = useRef<object | null>(null);
  const [itemCreation, setItemCreation] = useState<{
    target: ItemCreationTarget;
    definitionId?: string;
  } | null>(null);
  const [creationEntryScope, setCreationEntryScope] = useState<string | null>(null);
  const [cameraView, setCameraView] = useState<
    Pick<CameraState, 'projection' | 'rotationLocked' | 'following' | 'perspectiveLocked'>
  >({
    projection: 'orthographic',
    rotationLocked: false,
    perspectiveLocked: true,
    following: true,
  });
  const [open, setOpen] = useState<PanelId[]>([]),
    [selected, setSelected] = useState<string | null>(null),
    [targeting, setTargeting] = useState(false),
    [targetingPending, setTargetingPending] = useState(false),
    [picker, setPicker] = useState<PickerContext | null>(null),
    [hover, setHover] = useState<{
      entity: EntityView;
      point: { x: number; y: number };
      primary: boolean;
    } | null>(null);
  const [lethalReview, setLethalReview] = useState<{
    review: NonNullable<ApiResult['lethalReview']>;
    action: ActionOption;
    invitation?: true;
    timedAttack?: true;
  } | null>(null);
  const activeAttackInvitation = view?.player.attackReview?.review.id;
  useEffect(() => {
    setLethalReview((current) =>
      current?.invitation && current.review.id !== activeAttackInvitation ? null : current,
    );
  }, [activeAttackInvitation]);
  const [lethalBusyReviewId, setLethalBusyReviewId] = useState<string | null>(null);
  const lethalBusy = lethalBusyReviewId !== null && lethalBusyReviewId === lethalReview?.review.id;
  useEffect(
    () => setLethalReview(null),
    [
      view?.worldId,
      view?.saveTimeline,
      view?.access?.scope,
      view?.access?.controlGeneration,
      view?.player.life,
      view?.player.alive,
    ],
  );
  const [expandedWorkspaces, setExpandedWorkspaces] = useState<PanelId[]>(['inventory']);
  const [activityOpened, setActivityOpened] = useState(false);
  const [activityEntry, setActivityEntry] = useState<ActivityEntry>();
  const [workBatchEntry, setWorkBatchEntry] = useState<WorkBatchEntry>();
  const [retainedPanels, setRetainedPanels] = useState<PanelId[]>([]);
  const [actionSubject, setActionSubject] = useState<EntityView | null>(null);
  const [actionEntry, setActionEntry] = useState(0);
  const [conditionEntry, setConditionEntry] = useState(0);
  const [workEntry, setWorkEntry] = useState(0);
  const [choosingActionSubject, setChoosingActionSubject] = useState(false);
  const [placingConstruction, setPlacingConstruction] = useState(false);
  const subjectReturnPanels = useRef<PanelId[]>([]);
  const [storyRequest, setStoryRequest] = useState(0);
  const [plansRequest, setPlansRequest] = useState(0);
  const [settingsSection, setSettingsSection] = useState('reading');
  const gameReturnFocus = useRef<Element | null>(null);
  const panelOpeners = useRef(new Map<PanelId, Element>());
  const [loggingOut, setLoggingOut] = useState(false);
  const [gameError, setGameError] = useState('');
  const [mindDirty, setMindDirty] = useState(false);
  const [mindSwitchMessage, setMindSwitchMessage] = useState('');
  const [recoveryRequest, setRecoveryRequest] = useState<string | null>(null);
  const [inventionSeed, setInventionSeed] = useState<{
      id: string;
      text: string;
    } | null>(null),
    [mindId, setMindId] = useState<string | null>(null),
    [intelligenceSelection, setIntelligenceSelection] = useState<DiagnosticSelection | null>(null),
    [personPosition, setPersonPosition] = useState<{
      x: number;
      y: number;
      z: number;
      surfaceId: string;
    } | null>(null),
    [godEditors, setGodEditors] = useState<GodEditorWindow[]>([]),
    [openingDisclosure, setOpeningDisclosure] = useState<{ owner: string; expanded: boolean }>(),
    [pausePending, setPausePending] = useState(false),
    [speedPending, setSpeedPending] = useState(false),
    [width, setWidth] = useState(innerWidth),
    [height, setHeight] = useState(innerHeight);
  const [actionInput, setActionInput] = usePreference<ActionInputPreferences>(
    'open-legend:action-input',
    DEFAULT_ACTION_INPUT,
    isActionInputPreferences,
  );
  const [theme, setTheme] = usePreference('open-legend:theme', 'gildmoss', isTheme);
  const [characterPanelStyle, setCharacterPanelStyle] = usePreference(
    'open-legend:character-panel-style',
    '',
    (value): value is string => typeof value === 'string',
  );
  const [eventsQuick, setEventsQuick] = useState(false);
  const [craftingSection, setCraftingSection] = useState('recipes');
  const [tradeNegotiation, setTradeNegotiation] = useState<TradeNegotiationTarget | null>(null);
  const registerTradeNegotiation = useCallback((target: TradeNegotiationTarget, clear = false) => {
    const person = clear
      ? undefined
      : latest.current?.entities.find((entity) => entity.id === target.person.id);
    setTradeNegotiation((current) =>
      clear
        ? current?.element === target.element
          ? null
          : current
        : {
            ...target,
            person: {
              ...target.person,
              ...(person?.communicationReference
                ? { communicationReference: person.communicationReference }
                : {}),
            },
          },
    );
  }, []);
  const [tradeTarget, setTradeTarget] = useState<string | null>(null);
  useEffect(() => {
    setTradeTarget(null);
    setTradeNegotiation(null);
    setBagSheetVisible(false);
  }, [view?.worldId, view?.saveTimeline, view?.player.id, view?.access?.privateDraftScope]);
  const [scalePreference, setScalePreference] = usePreference<UiScalePreference>(
    'open-legend:ui-scale',
    'auto',
    isUiScalePreference,
  );
  const scale = resolveUiScale(scalePreference, width, height);
  const characterPanel = useCharacterPanelArt(characterPanelStyle, theme === 'gildmoss', scale);
  const [reduce, setReduce] = usePreference(
    'open-legend:reduce-motion',
    false,
    (v): v is boolean => typeof v === 'boolean',
  );
  const [visionGuide, setVisionGuide] = usePreference(
    'open-legend:vision-guide',
    false,
    (value): value is boolean => typeof value === 'boolean',
  );
  const [hearingGuide, setHearingGuide] = usePreference(
    'open-legend:hearing-guide',
    false,
    (value): value is boolean => typeof value === 'boolean',
  );
  const [shadowQuality, setShadowQuality] = usePreference<ShadowQuality>(
    'open-legend:shadow-quality',
    'economy',
    (v): v is ShadowQuality => v === 'detailed' || v === 'economy',
  );
  const [captionsPaused, setCaptionsPaused] = usePreference(
    'open-legend:captions-paused',
    false,
    (v): v is boolean => typeof v === 'boolean',
  );
  const [captionReadingScale, setCaptionReadingScale] = usePreference(
    'open-legend:caption-reading',
    1,
    (v): v is number => typeof v === 'number' && [1, 1.5, 2, 3].includes(v),
  );
  const [performance, setPerformance] = usePreference(
    'open-legend:show-performance',
    false,
    (value): value is boolean => typeof value === 'boolean',
  );
  const [captionOcclusions, setCaptionOcclusions] = useState<ScreenRect[]>([]);
  const missedCaptions = useMissedCaptions(true);
  const [eventsType, setEventsType] = useState('all');
  // Opening speech history from the missed-caption notice starts a fresh, unsearched list.
  const [eventsReset, setEventsReset] = useState(0);
  const canvas = useRef<HTMLCanvasElement>(null),
    hud = useRef<HTMLDivElement>(null),
    survival = useRef<HTMLElement>(null),
    scene = useRef<WorldRenderer | null>(null),
    latest = useRef(view),
    currentPicker = useRef(picker),
    targetingMode = useRef<string | null>(null),
    targetingRead = useRef<{
      controller: AbortController;
      identity: string;
      targetId: string;
    } | null>(null),
    targetingAllowed = useRef(false),
    handlers = useRef({
      select: (
        _e: EntityView | null,
        _p?: { x: number; y: number },
        _g?: { x: number; y: number; z: number; surfaceId: string },
      ) => {},
      move: (_p: { x: number; y: number; z: number; surfaceId: string }) => {},
      target: (_entity: EntityView) => {},
      nearbySelect: (_id: string) => {},
      nearbyContextMenu: (_id: string, _x: number, _y: number) => {},
      browseKnown: (_opener: HTMLElement) => {},
      beginPrimaryAction: (_entity: EntityView): string | null => null,
      commitPrimaryAction: (_id: string, _entity: EntityView) => {},
      cancelPrimaryAction: () => {},
    }),
    retryEntry = useRef(() => {});
  const settingsView = useMemo(
    () =>
      view
        ? {
            worldId: view.worldId,
            saveTimeline: view.saveTimeline,
            godMode: view.godMode,
            inventionPolicy: view.inventionPolicy,
          }
        : undefined,
    [view?.worldId, view?.saveTimeline, view?.godMode, view?.inventionPolicy],
  );
  const browseSettingsActions = useCallback(
    (opener: HTMLElement) => handlers.current.browseKnown(opener),
    [],
  );
  currentPicker.current = picker;
  const nearbyScope = view ? nearbyIdentity(view) : null;
  const selectNearby = useCallback(
    (id: string) => {
      const current = latest.current;
      if (current && nearbyIdentity(current) === nearbyScope) handlers.current.nearbySelect(id);
    },
    [nearbyScope],
  );
  const nearbyContextMenu = useCallback(
    (id: string, x: number, y: number) => {
      const current = latest.current;
      if (current && nearbyIdentity(current) === nearbyScope)
        handlers.current.nearbyContextMenu(id, x, y);
    },
    [nearbyScope],
  );

  const notify = useCallback((text: string) => setNotice(text), []);
  useEffect(() => {
    if (!notice) return;
    const id = setTimeout(() => setNotice(''), 6000);
    return () => clearTimeout(id);
  }, [notice]);
  useEffect(() => {
    configureJadeGlass({ enabled: theme === 'gildmoss', reduceMotion: reduce });
    document.documentElement.dataset.theme = theme;
    document.documentElement.dataset.reduceMotion = String(reduce);
    document.documentElement.style.setProperty('--ui-scale', String(scale));
  }, [theme, reduce, scale]);
  useEffect(() => {
    document.documentElement.dataset.lighting =
      view && !sunlightAtHour(view.clock.hour, view.clock.daylight).isDay ? 'night' : 'day';
  }, [view?.clock.hour, view?.clock.daylight]);
  useEffect(() => {
    document.title = view ? `Open Legend — ${view.presentation.worldName}` : 'Open Legend';
  }, [view?.presentation.worldName]);
  const { paused: tabPaused, acceptView, pause: pauseTab, isPaused, enter } = tab;
  const sceneProgress =
    view && sceneLoad?.owner === sceneLoadOwner(view)
      ? sceneLoad.progress
      : { phase: 'loading' as const, completed: 0, total: 0 };
  const sceneReady = sceneProgress.phase === 'ready' && !sceneError;
  const connected = transportReady && !tabPaused && !!view?.access?.controlling && sceneReady;
  const profile = usePlayerProfile(
    view?.access?.scope,
    transportReady && !tabPaused,
    open.includes('help') && settingsSection === 'graphics',
  );
  const aiJobs = view?.ai.jobs;
  const aiJobsRevision = useMemo(
    () => JSON.stringify(aiJobs?.map(({ id, status }) => [id, status])),
    [aiJobs],
  );
  const aiUsageVisible =
    transportReady && !tabPaused && (open.includes('ai') || open.includes('agent'));
  const aiUsage = usePlayerAiUsage(view?.access?.scope, aiUsageVisible, aiJobsRevision ?? '');
  targetingAllowed.current =
    connected &&
    !picker &&
    !choosingActionSubject &&
    !!view?.player.alive &&
    view.player.participation !== 'inactive';
  const creation = useCreationRequest(view, connected);
  const showEntry =
    !view || !sceneReady || (tabPaused && !tab.blocked && entryStatus.kind !== 'loading');
  const visibleEntryStatus: EntryStatus =
    view && sceneError
      ? { kind: 'scene-failed', message: sceneError }
      : view && tabPaused && !tab.blocked && !tab.resuming && entryStatus.kind === 'loading'
        ? { kind: 'paused' }
        : view && !sceneReady && !tabPaused && entryStatus.kind === 'loading'
          ? { kind: 'scene-loading', progress: sceneProgress }
          : entryStatus;
  const showFocusPause = !!view && tabPaused && !tab.blocked && !showEntry;
  const accept = useCallback(
    (next: GameView, reset = false) => {
      const previous = latest.current;
      if (
        previous?.access &&
        next.access &&
        previous.access.privateDraftScope === next.access.privateDraftScope &&
        next.access.controlGeneration < previous.access.controlGeneration
      )
        return;
      if (!reset && previous?.worldId === next.worldId && next.revision < previous.revision) return;
      acceptView(next);
      if (
        previous &&
        (previous.access?.scope !== next.access?.scope ||
          previous.saveTimeline !== next.saveTimeline)
      ) {
        // Keep the scene and private drafts through a same-owner control transfer.
        // A security/character/timeline change remounts private panels; only exact
        // unresolved command receipts may survive when their native owner still matches.
        if (
          previous.access?.privateDraftScope !== next.access?.privateDraftScope ||
          previous.saveTimeline !== next.saveTimeline
        ) {
          const previousOwner = commandRecoveryOwner(previous);
          // A successful load replaces the timeline, but its original outcome
          // remains readable under the same native checkpoint authority. This
          // exception never preserves an executable old-timeline command.
          clearAccess({
            preservePendingCommands:
              !!previousOwner && previousOwner === commandRecoveryOwner(next),
            preserveCheckpointResultsFor:
              previous.checkpoint?.recoveryScope === next.checkpoint?.recoveryScope
                ? next.checkpoint?.recoveryScope
                : undefined,
          });
          resetApplication();
          return;
        }
        setPicker(null);
        setHover(null);
        scene.current?.resetTransientCaptions();
      }
      acceptAccess(next);
      // Later stream frames and player actions must see the accepted view even
      // when React has not rendered it yet.
      latest.current = next;
      setView(next);
    },
    [resetApplication, acceptView],
  );
  const presenceScope = !tabPaused && view?.access?.controlling ? view.access.scope : undefined;
  useEffect(() => {
    if (!presenceScope) return;
    // Report verified control before the scene effect can begin cold graphics work.
    // docs/world-presentation.md#camera-and-settings
    return startPresence(presenceScope);
  }, [presenceScope]);
  useEffect(() => {
    let streamView: GameView | undefined;
    let bootstrapVersion = 0;
    let active = true,
      source: Subscription | undefined,
      timer: ReturnType<typeof setTimeout> | undefined;
    const schedule = (delay: number) => {
      if (!active || isPaused()) return;
      const previous = source;
      source = undefined;
      previous?.close();
      setConnected(false);
      clearTimeout(timer);
      timer = setTimeout(() => void bootstrap(), delay);
    };
    const refreshStreamAccess = (current: GameView) => {
      pauseTab();
      invalidateStreamAccess(current);
      resetApplication();
    };
    function connectEvents() {
      const current = streamView;
      if (!active || !current || isPaused()) return;
      clearTimeout(timer);
      source?.close();
      const controller = new AbortController();
      const connection = browserSubscription(
        eventsUrl(current),
        controller.signal,
        'game',
        (frame, context) => {
          context.throwIfStopped();
          if (!active || source !== connection) return;
          clearTimeout(timer);
          setConnected(true);
          if (frame.kind === 'comment') return;
          if (frame.event === 'timeline-changed') {
            source = undefined;
            connection.close();
            pauseTab();
            clearAccess({ preserveCheckpointResultsFor: current.checkpoint?.recoveryScope });
            resetApplication();
          } else if (frame.event === 'access-changed') {
            source = undefined;
            connection.close();
            refreshStreamAccess(streamView ?? current);
          } else if (frame.event === 'reset') {
            try {
              const reset = JSON.parse(frame.data) as GameView;
              streamView = reset;
              scene.current?.resetTransientCaptions();
              accept(reset, true);
            } catch {
              notify('A world update could not be read. Reconnecting…');
              schedule(250);
            }
          } else if (frame.event === 'patch') {
            try {
              if (!streamView) return;
              const next = applyGamePatch(streamView, JSON.parse(frame.data) as GamePatch);
              streamView = next;
              accept(next);
            } catch {
              schedule(250);
            }
          }
        },
      );
      source = connection;
      void connection.done
        .then((result) => {
          if (!active || source !== connection) return;
          source = undefined;
          setConnected(false);
          if (result.reason === 'closed') return;
          if (result.reason === 'connection_failed' && result.failure.kind === 'http_status') {
            const status = result.failure.status;
            if (status === 204) return;
            if (status === 409) {
              refreshStreamAccess(current);
              return;
            }
            if (status === 401 || status === 403) {
              pauseTab();
              clearAccess();
              authenticationRejected(status === 401 ? 'signed-out' : 'forbidden');
              return;
            }
          }
          schedule(6000);
        })
        .catch(() => {
          if (active && source === connection) schedule(6000);
        });
    }
    async function bootstrap(foreground = false) {
      if (blockedEntry.current) {
        setEntryStatus({ kind: blockedEntry.current });
        return;
      }
      const attempt = ++bootstrapVersion;
      clearTimeout(timer);
      source?.close();
      source = undefined;
      const acceptBootstrapView = (next: GameView) => {
        if (!active || attempt !== bootstrapVersion) return false;
        streamView = next;
        scene.current?.resetTransientCaptions();
        accept(next, true);
        setConnected(true);
        setEntryStatus({ kind: 'loading' });
        return true;
      };
      try {
        // Entry already reads fresh authority. Record a new foreground intent
        // before another lookup lets an older automatic attempt commit again.
        if (foreground && isPaused()) {
          await enter(acceptBootstrapView);
          return;
        }
        const initial = await getState();
        if (!acceptBootstrapView(initial)) return;
        if (isPaused()) {
          await enter((next) => {
            if (active && attempt === bootstrapVersion) accept(next, true);
          });
          return;
        }
        if (initial.access?.controlling) connectEvents();
      } catch (e) {
        if (active && attempt === bootstrapVersion) {
          setConnected(false);
          if (e instanceof WorldLoadingError) {
            // A load can remount the App before native restoration releases state reads.
            // Wait only for that explicit temporary state, under this entry's lifetime.
            setEntryStatus({ kind: 'loading' });
            timer = setTimeout(() => {
              if (active && attempt === bootstrapVersion) void bootstrap(foreground);
            }, 250);
            return;
          }
          if (e instanceof CharacterlessError) {
            clearAccess();
            onCharacterless();
            return;
          }
          if (e instanceof WorldCreationHostError) {
            latest.current = null;
            setView(null);
            streamView = undefined;
            setEntryStatus({ kind: 'creation-host', host: e.host });
            return;
          }
          if (e instanceof AccessError) {
            clearAccess();
            if (latest.current) {
              resetApplication();
              return;
            }
            setView(null);
            streamView = undefined;
          }
          if (e instanceof AccessError) {
            setEntryStatus({
              kind: e instanceof SignInRequiredError ? 'signed-out' : 'forbidden',
            });
            return;
          }
          setEntryStatus({
            kind: 'failed',
            message: e instanceof Error ? e.message : 'The world could not be loaded.',
          });
          // Existing play reconnects automatically; initial entry waits for an explicit retry.
          if (latest.current && !isPaused()) schedule(6000);
        }
      }
    }
    // Entry recovery replaces the presence stream. Ordinary successful writes
    // must use its committed publications instead of restarting the connection.
    retryEntry.current = () => {
      blockedEntry.current = undefined;
      void bootstrap(true);
    };
    void bootstrap();
    const hide = () => {
        clearTimeout(timer);
        source?.close();
        source = undefined;
        bootstrapVersion++;
      },
      show = (e: PageTransitionEvent) => {
        if (e.persisted) void bootstrap();
      };
    const focus = () => {
      // The original entry owns its deadline and Retry action. Foreground
      // recovery is for a tab that has already accepted a view.
      if (latest.current && isPaused()) void bootstrap(true);
    };
    const visibility = () => {
      // A visible tab need not receive a separate window-focus event. Reuse
      // entry admission; it still requires actual focus and current control.
      if (document.visibilityState === 'visible') focus();
    };
    window.addEventListener('focus', focus);
    document.addEventListener('visibilitychange', visibility);
    window.addEventListener('pagehide', hide);
    window.addEventListener('pageshow', show);
    return () => {
      active = false;
      source?.close();
      clearTimeout(timer);
      window.removeEventListener('focus', focus);
      document.removeEventListener('visibilitychange', visibility);
      window.removeEventListener('pagehide', hide);
      window.removeEventListener('pageshow', show);
    };
  }, [
    accept,
    notify,
    onCharacterless,
    tabPaused,
    pauseTab,
    isPaused,
    enter,
    resetApplication,
    authenticationRejected,
  ]);
  // A wide, short window can leave less room than one action button below the
  // condition card. Reuse the existing sheet without shrinking text or drafts.
  // docs/projects/parallel-batch-01-playable-week/camp-activities.md#engineer-3-implementation-plan--october-2-2026
  const needsSheet = (nextWidth: number, nextHeight: number) => {
    const nextScale = resolveUiScale(scalePreference, nextWidth, nextHeight);
    return nextWidth / nextScale < 720 || nextHeight / nextScale <= 600;
  };
  const narrow = needsSheet(width, height);
  // Full meters, the clock and useful current-work details need a horizontal
  // launcher strip on short narrow screens; centered rails leave too little room.
  const shortHud = narrow && height / scale < 780;
  const inspectedEntities = new Map(
    inspectors.length ? view?.entities.map((entity) => [entity.id, entity] as const) : [],
  );
  const raisedInspector = inspectors.some((entry) => entry.id === activeInspector)
    ? activeInspector
    : (inspectors.at(-1)?.id ?? null);
  const bagSheetShowing = narrow && bagSheetVisible && open.at(-1) !== 'game';
  const inspectorSheetVisible =
    narrow &&
    !bagSheetShowing &&
    activeInspector !== null &&
    inspectors.length > 0 &&
    open.at(-1) !== 'game';
  const inspectorOptions = inspectors.map(({ id }) => ({
    id,
    label: inspectedEntities.get(id)?.name ?? 'Out of sight',
  }));
  const canUseWorldAgent = view?.access?.canUseWorldAgent ?? false;
  const canInspectIntelligence = !!(view?.godMode || view?.access?.canInspectIntelligence);
  const canInspectWorld = !!(view?.godMode || view?.access?.canInspectWorld);
  useEffect(() => {
    if (!canUseWorldAgent)
      setOpen((panels) =>
        panels.includes('world-editor') ? panels.filter((id) => id !== 'world-editor') : panels,
      );
  }, [canUseWorldAgent]);
  useEffect(() => {
    if (!canInspectWorld)
      setOpen((panels) =>
        panels.includes('world-inspection')
          ? panels.filter((id) => id !== 'world-inspection')
          : panels,
      );
  }, [canInspectWorld]);
  const panelVisible = (id: PanelId) =>
    (id !== 'world-editor' || canUseWorldAgent) &&
    (id !== 'world-inspection' || canInspectWorld) &&
    open.includes(id) &&
    (!narrow || (open.at(-1) === id && !inspectorSheetVisible && !bagSheetShowing));
  const inventoryFeedbackVisible = useRef(false);
  const activityFeedbackVisible = useRef(false);
  useLayoutEffect(() => {
    // A delayed acknowledgement belongs to the panel currently shown, not its dispatch closure.
    inventoryFeedbackVisible.current = panelVisible('character');
    activityFeedbackVisible.current = connected && panelVisible('activity');
    return () => {
      inventoryFeedbackVisible.current = false;
      activityFeedbackVisible.current = false;
    };
  }, [connected, narrow, open, inspectorSheetVisible]);
  useEffect(() => {
    const resize = () => {
      if (!narrow && needsSheet(innerWidth, innerHeight)) {
        const focused = document.activeElement;
        const panel = focused?.closest('.ol-panel');
        if (panel) {
          // The single visible sheet must follow the panel being edited, rather
          // than hide its focused input in favor of a more recently opened panel.
          setOpen((panels) => {
            const current = panels.find(
              (id) => (id === 'nearby' ? 'nearbyPanel' : `${id}Panel`) === panel.id,
            );
            return current ? [...panels.filter((id) => id !== current), current] : panels;
          });
          requestAnimationFrame(() => {
            if (
              focused instanceof HTMLElement &&
              focused.isConnected &&
              !focused.closest('[hidden]') &&
              document.activeElement === document.body
            )
              focused.focus({ preventScroll: true });
          });
        }
      }
      setWidth(innerWidth);
      setHeight(innerHeight);
    };
    window.addEventListener('resize', resize);
    return () => window.removeEventListener('resize', resize);
  }, [scalePreference, narrow]);
  const worldVisible = view !== null && sceneReady && (!tabPaused || tab.blocked);
  const aimPanel =
    view?.player.action?.controls &&
    ((narrow && open.length > 0) || expandedWorkspaces.some((id) => open.includes(id)))
      ? open.at(-1)
      : undefined;
  useEffect(() => {
    if (!worldVisible || !survival.current || !hud.current || !canvas.current) return;
    return observeHudLayout(hud.current, canvas.current, survival.current, setCaptionOcclusions);
  }, [
    worldVisible,
    width,
    height,
    scale,
    open,
    inspectors,
    activeInspector,
    expandedWorkspaces,
    choosingActionSubject,
    tabPaused,
    !!view?.player.action?.controls,
    !!view?.player.hasWork,
    aimPanel,
    theme,
    characterPanel.art,
  ]);
  const workspaceWidth = Math.min(792, Math.max(336, width / scale - 184));
  function toggleWorkspace(id: PanelId) {
    setExpandedWorkspaces((current) =>
      current.includes(id) ? current.filter((value) => value !== id) : [...current, id],
    );
    setOpen((current) => [...current.filter((value) => value !== id), id]);
  }
  function fit(panels: PanelId[]) {
    const available = width / scale;
    if (narrow) return panels;
    // Game overlays the current tasks; its width must never evict one of them.
    const hasGame = panels.includes('game');
    let result = panels.filter((id) => id !== 'game');
    const size = (id: PanelId) =>
      centeredWorkspaces.includes(id)
        ? id === 'world-editor' && expandedWorkspaces.includes(id)
          ? available - 48
          : mainWorkspaces.includes(id)
            ? Math.min(1152, available - 48, width < 1280 ? width * 0.78 : Infinity)
            : Math.min(id === 'world-editor' ? 1088 : 1024, available - 48)
        : expandedWorkspaces.includes(id)
          ? workspaceWidth
          : panelInfo[id].wide
            ? 504
            : 336;
    // The Game dock retains the shared edge inset even while another dock is centered.
    const edgeDock = hud.current?.querySelector('.ol-dock-game');
    const sideInset = edgeDock ? parseFloat(getComputedStyle(edgeDock).right) : 92;
    const overlapsMain = () => {
      const main = result.find((id) => centeredWorkspaces.includes(id));
      // A centered workspace leaves only half the spare width on either side.
      // Summed panel widths alone incorrectly admit overlapping side docks.
      return (
        main !== undefined &&
        (['left', 'right'] as const).some((side) => {
          const panels = result.filter((id) => id !== main && panelInfo[id].side === side);
          return (
            panels.length > 0 &&
            panels.reduce((n, id) => n + size(id) + 16, sideInset) > (available - size(main)) / 2
          );
        })
      );
    };
    while (
      result.length > 1 &&
      (overlapsMain() ||
        result.reduce((n, id) => n + size(id) + 16, 0) > available - 220 ||
        (available < 1100 &&
          result.filter((id) => panelInfo[id].side === panelInfo[result.at(-1)!].side).length > 1))
    )
      result.shift();
    return hasGame ? [...result, 'game' as const] : result;
  }
  function show(id: PanelId) {
    if (id === 'world-editor' && !canUseWorldAgent) return;
    if (id === 'world-inspection' && !canInspectWorld) return;
    if (id === 'inventory') id = 'character';
    if (!panelVisible(id) && document.activeElement)
      panelOpeners.current.set(id, document.activeElement);
    setTargetMode(false);
    if (id === 'game') {
      if (!panelVisible('game')) gameReturnFocus.current = document.activeElement;
      const opener = document.activeElement;
      setOpen((panels) => [...panels.filter((panel) => panel !== 'game'), 'game']);
      requestAnimationFrame(() => {
        const target = document.querySelector<HTMLButtonElement>('#gamePanel .ol-game-return');
        if (
          target &&
          !target.closest('[hidden]') &&
          (document.activeElement === opener || document.activeElement === document.body)
        )
          target.focus({ preventScroll: true });
      });
      return;
    }
    gameReturnFocus.current = null;
    setBagSheetVisible(false);
    setActiveInspector(null);
    if ([...mainWorkspaces, 'help', 'checkpoints', 'mind', 'intelligence'].includes(id))
      setRetainedPanels((current) => (current.includes(id) ? current : [...current, id]));
    if (id === 'activity') setActivityOpened(true);
    // Opening speech history is the recovery path, so it settles the missed-caption notice.
    if (id === 'events') missedCaptions.clear();
    setOpen((v) =>
      fit([
        ...v.filter(
          (p) =>
            p !== id &&
            p !== 'game' &&
            // Centered workspaces fill their dock. Keep task drafts mounted,
            // without squeezing another task into the same full-width surface.
            !(
              (centeredWorkspaces.includes(id) && centeredWorkspaces.includes(p)) ||
              (panelInfo[id].side === panelInfo[p].side &&
                (centeredWorkspaces.includes(id) || centeredWorkspaces.includes(p)))
            ),
        ),
        id,
      ]),
    );
  }
  function openGameTask(id: PanelId) {
    const opener = document.activeElement;
    show(id);
    requestAnimationFrame(() => {
      const target = document.getElementById(`${id}Panel`);
      if (
        target &&
        !target.closest('[hidden]') &&
        (document.activeElement === opener || document.activeElement === document.body)
      )
        target
          .querySelector<HTMLButtonElement>('.ol-panel-tools button')
          ?.focus({ preventScroll: true });
    });
  }
  function hide(id: PanelId) {
    if (id === 'inventory') containerOpening.cancel();
    const focused = document.activeElement;
    const returnTo = id === 'game' ? gameReturnFocus.current : panelOpeners.current.get(id);
    if (id === 'game') gameReturnFocus.current = null;
    const ownsFocus =
      focused === document.body ||
      (focused instanceof HTMLElement &&
        focused.closest(`#${id === 'nearby' ? 'nearbyPanel' : `${id}Panel`}`));
    setOpen((v) => v.filter((p) => p !== id));
    if (ownsFocus)
      requestAnimationFrame(() => {
        if (document.activeElement !== document.body && document.activeElement !== focused) return;
        if (
          returnTo instanceof HTMLElement &&
          returnTo.isConnected &&
          !returnTo.closest('[hidden], [inert], [aria-hidden="true"]')
        ) {
          returnTo.focus({ preventScroll: true });
          return;
        }
        const launcher = document.getElementById(`launcher-${id}`);
        (launcher ?? document.getElementById('gameMenuButton') ?? canvas.current)?.focus({
          preventScroll: true,
        });
        // Toolbar entry restores its remembered child synchronously. An explicit
        // panel return must finish on its own launcher without changing Tab reentry.
        if (
          launcher &&
          document.activeElement !== launcher &&
          launcher.closest('[role="toolbar"]')?.contains(document.activeElement)
        )
          launcher.focus({ preventScroll: true });
        if (launcher && document.activeElement === launcher)
          launcher.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      });
  }
  function toggle(id: PanelId) {
    if (id === 'inventory') id = 'character';
    if (panelVisible(id) && !inspectorSheetVisible && (id === 'game' || !open.includes('game')))
      hide(id);
    else show(id);
  }
  function showInspector(id: string) {
    gameReturnFocus.current = null;
    setBagSheetVisible(false);
    setOpen((panels) => panels.filter((panel) => panel !== 'game'));
    const focused = document.activeElement;
    setActiveInspector(id);
    if (narrow)
      requestAnimationFrame(() => {
        if (document.activeElement !== document.body && document.activeElement !== focused) return;
        const inspection = [...document.querySelectorAll<HTMLElement>('[data-inspector-id]')].find(
          (element) => element.dataset.inspectorId === id && !element.hidden,
        );
        inspection
          ?.querySelector<HTMLElement>('.ol-inspector-switch input, .ol-panel-tools button')
          ?.focus({ preventScroll: true });
      });
  }
  function closeInspector(id: string) {
    const remaining = inspectors.filter((entry) => entry.id !== id);
    const focused = document.activeElement;
    const ownsFocus =
      focused === document.body ||
      (focused instanceof HTMLElement &&
        focused.closest<HTMLElement>('[data-inspector-id]')?.dataset.inspectorId === id);
    setInspectors(remaining);
    setActiveInspector((current) => (current === id ? (remaining.at(-1)?.id ?? null) : current));
    if (ownsFocus)
      requestAnimationFrame(() => {
        if (document.activeElement !== document.body && document.activeElement !== focused) return;
        const next = remaining.at(-1)?.id;
        const inspection = [...document.querySelectorAll<HTMLElement>('[data-inspector-id]')].find(
          (element) => element.dataset.inspectorId === next && !element.hidden,
        );
        const panel = open.length ? document.getElementById(`${open.at(-1)}Panel`) : null;
        const target = inspection ?? (panel?.closest('[hidden]') ? null : panel);
        (
          target?.querySelector<HTMLButtonElement>('.ol-panel-tools button') ?? canvas.current
        )?.focus({ preventScroll: true });
      });
  }
  useEffect(() => setOpen((v) => fit(v)), [width, height, scale, expandedWorkspaces]);
  async function sendCommand(
    action: ActionOption,
    request?: CommandRequestIdentity,
    acknowledgement: 'notice' | 'inventory' | 'activity' = 'notice',
  ): Promise<ApiResult> {
    if (
      (isPaused() &&
        !['inspect-inventory', 'cancel', 'goal', 'journal'].includes(action.command.type) &&
        !(
          action.command.type === 'handover' &&
          ['withdraw', 'decline'].includes(action.command.handoverOperation ?? '')
        )) ||
      !latest.current?.access?.controlling
    ) {
      return { ok: false, code: 'paused', message: 'Resume here to play.' };
    }
    if (!connected) {
      notify('Reconnect to the world.');
      return { ok: false, code: 'offline', message: 'Reconnect to the world.' };
    }
    if (!action.enabled) {
      notify(action.reason ?? 'This action is unavailable.');
      return {
        ok: false,
        code: 'unavailable',
        message: action.reason ?? 'This action is unavailable.',
      };
    }
    setPicker(null);
    setTargetMode(false);
    const requestedLife = latest.current?.player.life;
    const currentCommandOwner = () =>
      JSON.stringify([
        latest.current?.worldId,
        latest.current?.saveTimeline,
        latest.current?.player.id,
        latest.current?.player.life,
        latest.current?.access?.scope,
        latest.current?.access?.controlGeneration,
      ]);
    const requestedOwner = currentCommandOwner();
    // A task switch replaces this group; its pending result still belongs to the original reader.
    const activityFeedback =
      acknowledgement === 'activity'
        ? hud.current?.querySelector('#activityPanel .ol-camp-activities')
        : null;
    try {
      const r = await post('/api/command', {
        commandId: request?.commandId ?? crypto.randomUUID(),
        commandEpoch: request?.commandEpoch ?? view?.commandEpoch,
        command: action.command,
      });
      // The original caller may still recover its receipt, but a later character
      // or control session must not receive that action's notification or prompt.
      // docs/ui-ux/react.md#effects-asynchronous-work-and-mutations
      if (requestedOwner !== currentCommandOwner()) return r;
      // Held input owns its gesture's lifetime; its hook opens a review only
      // after checking that a late acknowledgement still belongs to that gesture.
      if (r.lethalReview && action.command.execution) return r;
      if (
        r.lethalReview &&
        !latest.current?.clock.paused &&
        !latest.current?.player.death &&
        latest.current?.player.life === requestedLife
      ) {
        setLethalReview({ review: r.lethalReview, action });
        return r;
      }
      const feedback =
        acknowledgement === 'inventory' && inventoryFeedbackVisible.current
          ? hud.current?.querySelector('#inventoryPanel .ol-inventory-feedback')
          : acknowledgement === 'activity' &&
              activityFeedbackVisible.current &&
              activityFeedback?.isConnected
            ? activityFeedback
            : null;
      const localReceipt = feedback && !feedback.closest('[hidden], [inert], [aria-hidden="true"]');
      if (!r.ok || (r.code !== 'accepted' && !localReceipt)) notify(r.message);
      return r;
    } catch (e) {
      const message = `${String(e)} The action's outcome is unconfirmed. Check Events and the world before repeating it; a missing event does not prove it failed.`;
      if (requestedOwner === currentCommandOwner()) notify(message);
      return {
        ok: false,
        code: 'unconfirmed',
        message,
      };
    }
  }
  const containerOpening = useContainerOpening(view, connected, sendCommand);
  function command(
    action: ActionOption,
    request?: CommandRequestIdentity,
    acknowledgement: 'notice' | 'inventory' | 'activity' = 'notice',
  ): Promise<ApiResult> {
    if (connected && action.enabled) containerOpening.stopFollowing();
    if (
      !request &&
      action.command.type === 'cancel' &&
      (action.command.expectedWork || action.command.expectedActionId)
    )
      return stopOperations.dispatch(action);
    return sendCommand(action, request, acknowledgement);
  }
  const currentRequestOwner = {
    worldId: view?.worldId ?? '',
    actorId: view?.player.id ?? '',
    timeline: view?.saveTimeline,
    scope: view?.access?.scope ?? '',
    recoveryScope: view?.access?.commandRecoveryScope,
    epoch: view?.commandEpoch,
    connected,
    command: sendCommand,
  };
  const stopOperations = useInventoryCommand({ ...currentRequestOwner, task: 'stop' });
  const tradeEndOperations = useInventoryCommand({ ...currentRequestOwner, task: 'trade-ending' });
  const stopChoice = view?.player.controls.find(
    (action) => action.enabled && action.command.type === 'cancel' && !!action.command.expectedWork,
  );
  // Inventory and the separate Trade window share one retained request owner.
  // Its receipt remains reachable after either entrance or the person disappears.
  const tradeOperations = useInventoryCommand({
    worldId: view?.worldId ?? '',
    actorId: view?.player.id ?? '',
    timeline: view?.saveTimeline,
    scope: view?.access?.scope ?? '',
    recoveryScope: view?.access?.commandRecoveryScope,
    epoch: view?.commandEpoch,
    connected,
    task: 'trade',
    command,
    // Native commits publish through the existing live stream. Bootstrapping
    // here would close that presence and interrupt the player's ongoing work.
  });
  const tradeRequestKey = view
    ? inventoryCommandKey(
        view.access?.commandRecoveryScope,
        view.worldId,
        view.player.id,
        view.saveTimeline,
        'trade',
      )
    : undefined;
  const [workBatchResolution, setWorkBatchResolution] = useState(0);
  // Crafting and Current task are two presentations of the same finite-work request.
  const workBatchOperations = useInventoryCommand({
    worldId: view?.worldId ?? '',
    actorId: view?.player.id ?? '',
    timeline: view?.saveTimeline,
    scope: view?.access?.scope ?? '',
    recoveryScope: view?.access?.commandRecoveryScope,
    epoch: view?.commandEpoch,
    connected,
    task: 'work-batch',
    command: (action, request) =>
      command(action, request, panelVisible('activity') ? 'activity' : 'notice'),
    onResolved() {
      setWorkBatchResolution((revision) => revision + 1);
    },
  });
  function activateBagWindow() {
    gameReturnFocus.current = null;
    setOpen((panels) => panels.filter((panel) => panel !== 'game'));
    setActiveInspector(null);
    setBagSheetVisible(true);
  }
  function showBelongings(opener?: HTMLElement) {
    const owner = view?.access?.scope;
    const focused = document.activeElement;
    show('character');
    // Only explicit bag navigation moves focus. Automatic responsive changes keep
    // the current quantity/detail focus and its exact collection endpoints.
    if (!opener || !owner) return;
    requestAnimationFrame(() => {
      if (
        latest.current?.access?.scope !== owner ||
        (document.activeElement !== document.body && document.activeElement !== focused)
      )
        return;
      const target = hud.current?.querySelector<HTMLInputElement>(
        '#inventoryPanel .ol-inventory-search input',
      );
      if (
        target?.isConnected &&
        target.getClientRects().length &&
        !target.closest('[hidden], [inert], [aria-hidden="true"]')
      )
        target.focus({ preventScroll: true });
    });
  }
  function openContainer(entity: EntityView, opener?: Element | null) {
    setExpandedWorkspaces((current) =>
      current.includes('inventory') ? current : [...current, 'inventory'],
    );
    show('inventory');
    setPicker(null);
    containerOpening.open(entity, opener instanceof HTMLElement ? opener : canvas.current);
  }
  function openActivity(entry?: ActivityEntry) {
    setWorkBatchEntry(undefined);
    setActivityEntry(entry);
    show('activity');
    setPicker(null);
  }
  async function confirmLethalAttack() {
    if (!lethalReview || lethalBusy) return;
    const confirmingReviewId = lethalReview.review.id;
    setLethalBusyReviewId(confirmingReviewId);
    try {
      const result =
        lethalReview.timedAttack || lethalReview.action.command.execution
          ? await attack.confirmReview(lethalReview.action, lethalReview.review.id)
          : await command({
              ...lethalReview.action,
              command: { ...lethalReview.action.command, lethalReviewId: lethalReview.review.id },
            });
      if (!('lethalReview' in result) || !result.lethalReview)
        setLethalReview((current) =>
          current?.review.id === lethalReview.review.id ? null : current,
        );
    } finally {
      setLethalBusyReviewId((current) => (current === confirmingReviewId ? null : current));
    }
  }
  function talk(id: string) {
    const current = latest.current;
    const recipient = current?.entities.find((entity) => entity.id === id && entity.canTalk);
    if (!current || !recipient) return;
    setWorldIntent({
      mode: 'speak',
      targetId: recipient.communicationReference ?? id,
      label: namePhrase(recipient, 'indefinite'),
      owner: JSON.stringify([current.worldId, current.saveTimeline, current.player.id]),
    });
    setPicker(null);
  }
  function addressPerson(id: string, label: string) {
    const current = latest.current;
    if (!current) return;
    const visible = current.entities.find((entity) => entity.id === id);
    setWorldIntent({
      mode: 'speak',
      targetId: id,
      label: visible ? namePhrase(visible, 'indefinite') : label,
      owner: JSON.stringify([current.worldId, current.saveTimeline, current.player.id]),
    });
    setPicker(null);
    hide('events');
  }
  function talkAbout(item: { itemId: string; name: string; recipientId?: string }) {
    const current = latest.current;
    if (!current) return;
    const recipient = current.entities.find(
      (entity) => entity.canTalk && entity.id === item.recipientId,
    );
    setWorldIntent({
      mode: 'speak',
      ...(recipient
        ? {
            targetId: recipient.communicationReference ?? recipient.id,
            label: namePhrase(recipient, 'indefinite'),
          }
        : {}),
      item: { id: item.itemId, name: item.name },
      owner: JSON.stringify([current.worldId, current.saveTimeline, current.player.id]),
    });
    setPicker(null);
  }
  function invent(text = '') {
    if (!canUseWorldAgent) return;
    setInventionSeed({ id: crypto.randomUUID(), text });
    setCraftingSection('invention');
    show('crafting');
    setPicker(null);
  }
  function describeAction(subject: EntityView | null) {
    setActionSubject(subject);
    setActionEntry((value) => value + 1);
    setPicker(null);
    show('character');
  }
  function chooseActionSubject() {
    setTargetMode(false);
    subjectReturnPanels.current = open;
    setChoosingActionSubject(true);
    setPicker(null);
    setOpen([]);
    requestAnimationFrame(() => canvas.current?.focus());
  }
  function closePicker() {
    const opener = picker?.opener;
    setPicker(null);
    if (opener?.isConnected && opener.getClientRects().length) {
      opener.focus({ preventScroll: true });
    } else canvas.current?.focus();
  }
  function finishActionSubject(subject?: EntityView) {
    if (subject) {
      const current = latest.current;
      const permitted =
        current &&
        (subject.id === current.player.id ||
          current.entities.some((entity) => entity.id === subject.id));
      if (!permitted) return notify('That subject is no longer in view. Choose another or cancel.');
      setActionSubject(subject);
      setActionEntry((value) => value + 1);
    }
    setChoosingActionSubject(false);
    setOpen(fit([...subjectReturnPanels.current.filter((id) => id !== 'character'), 'character']));
  }
  function readStory() {
    setStoryRequest((value) => value + 1);
    show('journal');
  }
  function openMind(actorId: string) {
    if (mindDirty && mindId !== actorId) {
      setMindSwitchMessage('Save or discard these notes before inspecting someone else.');
      show('mind');
      return;
    }
    setMindSwitchMessage('');
    setMindId(actorId);
    show('mind');
  }
  async function leaveAccount() {
    if (loggingOut) return;
    setLoggingOut(true);
    setGameError('');
    try {
      await logOut();
    } catch (error) {
      setGameError(error instanceof Error ? error.message : 'Could not log out. Try again.');
    } finally {
      setLoggingOut(false);
    }
  }
  function inspect(entity: EntityView) {
    const current = latest.current;
    const permitted =
      current &&
      (entity.id === current.player.id || current.entities.some((e) => e.id === entity.id));
    if (!permitted) {
      notify(`${current?.player.name ?? 'Your character'} can't see this.`);
      return;
    }
    if (scene.current && !scene.current.select(entity.id)) return;
    setSelected(entity.id);
    if (entity.id === view?.player.id) show('character');
    else {
      setInspectors((current) => {
        const existing = current.find((entry) => entry.id === entity.id);
        if (existing) return current;
        const used = new Set(current.map((entry) => entry.slot));
        let slot = 0;
        while (used.has(slot)) slot++;
        return [...current.filter((entry) => entry.id !== entity.id), { id: entity.id, slot }];
      });
      showInspector(entity.id);
    }
    setPicker(null);
  }
  function clearSelection() {
    setTargetMode(false);
    setSelected(null);
    scene.current?.select(null);
  }
  function setTargetMode(active: boolean) {
    targetingRead.current?.controller.abort();
    targetingRead.current = null;
    targetingMode.current =
      active && latest.current ? equippedTargetIdentity(latest.current) : null;
    setTargeting(!!targetingMode.current);
    setTargetingPending(false);
  }
  function openPicker(next: Omit<PickerContext, 'opener'> & { opener?: Element }) {
    // Native canvas events can precede React's render/effects. Invalidate the old
    // targeting read now, before it can complete during that deferred render.
    setTargetMode(false);
    setPicker({ ...next, opener: next.opener instanceof HTMLElement ? next.opener : undefined });
  }
  async function useEquippedTarget(entity: EntityView) {
    const current = latest.current;
    const item = current?.player.equippedTargetItem;
    if (!current || !item || !targetingAllowed.current || !targetingMode.current) return;
    const identity = equippedTargetIdentity(current);
    if (targetingMode.current !== identity || !current.entities.some((row) => row.id === entity.id))
      return setTargetMode(false);
    targetingRead.current?.controller.abort();
    // Replacing the clicked target cancels this read, never queues another command.
    const request = { controller: new AbortController(), identity, targetId: entity.id };
    targetingRead.current = request;
    setTargetingPending(true);
    const isCurrent = () => {
      const latestView = latest.current;
      return (
        targetingRead.current === request &&
        !request.controller.signal.aborted &&
        targetingAllowed.current &&
        targetingMode.current === identity &&
        !!latestView &&
        equippedTargetIdentity(latestView) === identity &&
        latestView.entities.some((row) => row.id === request.targetId)
      );
    };
    try {
      const result = await post<{ ok: boolean; message?: string; catalogue: ActionCatalogue }>(
        '/api/actions',
        { equipped: true, itemId: item.id, targetId: entity.id },
        request.controller.signal,
      );
      if (!isCurrent()) return;
      if (!result.ok) throw new Error(result.message ?? 'This equipped use could not be checked.');
      const choice = result.catalogue.actions[0];
      if (!choice) return notify('Your equipped item has no available use on this target.');
      if (
        result.catalogue.actions.length !== 1 ||
        choice.intent.kind !== 'command' ||
        choice.intent.command.itemId !== item.id ||
        choice.intent.command.targetId !== entity.id ||
        choice.intent.command.autoEquip === true
      )
        throw new Error('The equipped choice changed. Choose the target again.');
      if (!choice.enabled) return notify(choice.reason ?? 'This equipped use is unavailable.');
      run(choice);
    } catch (error) {
      if (isCurrent())
        notify(error instanceof Error ? error.message : 'Could not check this equipped use.');
    } finally {
      if (targetingRead.current === request) {
        targetingRead.current = null;
        setTargetingPending(false);
      }
    }
  }
  const attack = useActionExecution({
    view,
    connected: connected && !tabPaused,
    scene,
    preferences: actionInput,
    blocked:
      !!picker || targeting || choosingActionSubject || placingConstruction || !!lethalReview,
    ownReview: !!(lethalReview?.timedAttack || lethalReview?.action.command.execution),
    command,
    onReview: (action, review, invitation) =>
      setLethalReview({ action, review, invitation, timedAttack: true }),
    notify,
  });
  const primaryAction = usePrimaryAction(
    view,
    connected && !tabPaused,
    hover?.primary ? hover.entity : null,
    run,
    notify,
  );
  handlers.current = {
    beginPrimaryAction: primaryAction.begin,
    commitPrimaryAction: primaryAction.commit,
    cancelPrimaryAction: primaryAction.cancel,
    browseKnown: (opener) => browseActions({ catalogue: true }, opener),
    nearbySelect: (id) => {
      const entity = latest.current?.entities.find((entry) => entry.id === id);
      if (entity)
        choosingActionSubject
          ? finishActionSubject(entity)
          : attack.mode
            ? attack.selectSubject(entity)
            : inspect(entity);
    },
    nearbyContextMenu: (id, x, y) => {
      const entity = latest.current?.entities.find((entry) => entry.id === id);
      if (!entity) return;
      if (choosingActionSubject) return finishActionSubject(entity);
      openPicker({ entity, context: { targetId: id }, point: { x, y } });
    },
    target: (entity) => {
      if (choosingActionSubject) return;
      void useEquippedTarget(entity);
    },
    select: (entity, point, ground) => {
      if (choosingActionSubject) {
        if (entity) finishActionSubject(entity);
        return;
      }
      if (point) {
        openPicker({
          context: {
            ...(entity ? { targetId: entity.id } : {}),
            ...(ground ? { position: ground } : {}),
          },
          point,
          entity,
        });
        setHover(null);
      } else if (entity) inspect(entity);
      else {
        clearSelection();
      }
    },
    move: (position) => {
      if (choosingActionSubject) return;
      void command({
        id: 'move',
        label: 'Walk',
        enabled: !latest.current?.clock.paused,
        // Loaded worlds start paused; blocked movement is not a lost connection.
        reason: latest.current?.clock.paused ? 'Press Play to resume the world.' : undefined,
        command: { type: 'move', position },
      });
    },
  };
  const failScene = useCallback((error: unknown) => {
    scene.current?.destroy();
    scene.current = null;
    setSceneCreated(false);
    setSceneError(String(error));
  }, []);
  useEffect(() => {
    const initial = latest.current;
    const surface = canvas.current;
    if (!initial || !surface || sceneError || scene.current || tabPaused) return;
    let cancelled = false;
    let frame = 0;
    let task: number | undefined;
    let allocated: WorldRenderer | null = null;
    let renderer: WorldRenderer | null = null;
    const discard = () => {
      allocated?.destroy();
      allocated = null;
    };
    const current = () => {
      const next = latest.current;
      return (
        !cancelled &&
        !isPaused() &&
        canvas.current === surface &&
        next?.worldId === initial.worldId &&
        next.saveTimeline === initial.saveTimeline &&
        next.access?.scope === initial.access?.scope &&
        next.player.id === initial.player.id
      );
    };
    // Graphics allocation and the first world draw can each block. Give input
    // and paint a turn between them, without postponing ordinary view updates.
    const schedule = (next: () => void) => {
      frame = requestAnimationFrame(() => {
        frame = requestAnimationFrame(() => {
          task = window.setTimeout(next, 0);
        });
      });
    };
    schedule(() => {
      if (!current()) return;
      try {
        allocated = createWorldRenderer(surface, {
          loadingChanged: (progress) => {
            // The installed renderer survives focus/control changes. Its own
            // preparation generation rejects old work after a new view is set.
            if (!renderer || (scene.current !== renderer && allocated !== renderer)) return;
            setSceneLoad({ owner: rendererViewOwner.current, progress });
            if (progress.phase === 'failed') failScene(progress.message);
          },
          select: (...args) => handlers.current.select(...args),
          move: (p) => handlers.current.move(p),
          target: (entity) => handlers.current.target(entity),
          beginPrimaryAction: (entity) => handlers.current.beginPrimaryAction(entity),
          commitPrimaryAction: (id, entity) => handlers.current.commitPrimaryAction(id, entity),
          cancelPrimaryAction: () => handlers.current.cancelPrimaryAction(),
          hover: (entity, point, primary) =>
            setHover((previous) =>
              previous?.entity === entity &&
              previous.point.x === point.x &&
              previous.point.y === point.y &&
              previous.primary === primary
                ? previous
                : entity
                  ? { entity, point, primary }
                  : null,
            ),
          selectionDenied: notify,
          cameraChanged: ({ projection, rotationLocked, following, perspectiveLocked }) =>
            setCameraView((previous) =>
              previous.projection === projection &&
              previous.rotationLocked === rotationLocked &&
              previous.following === following &&
              previous.perspectiveLocked === perspectiveLocked
                ? previous
                : { projection, rotationLocked, following, perspectiveLocked },
            ),
        });
        renderer = allocated;
        allocated.setSuspended(true);
        schedule(() => {
          if (!current()) {
            discard();
            return;
          }
          scene.current = allocated;
          allocated = null;
          setSceneCreated(true);
        });
      } catch (error) {
        discard();
        failScene(error);
      }
    });
    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
      clearTimeout(task);
      discard();
    };
  }, [
    view?.worldId,
    view?.saveTimeline,
    view?.access?.scope,
    view?.player.id,
    sceneError,
    tabPaused,
    isPaused,
    failScene,
  ]);
  useEffect(() => {
    if (!view || !scene.current || sceneError) return;
    try {
      scene.current.setSuspended(tabPaused);
      scene.current.setShadowQuality(shadowQuality);
      scene.current.setPerceptionOptions({
        vision: visionGuide,
        hearing: hearingGuide,
      });
      rendererViewOwner.current = sceneLoadOwner(view);
      scene.current.setView(view);
    } catch (error) {
      failScene(error);
    }
  }, [view, sceneError, shadowQuality, tabPaused, sceneCreated, failScene]);
  useEffect(() => {
    scene.current?.setPlayerPreferences(profile.profile?.preferences);
  }, [profile.profile?.preferences, sceneCreated]);
  useEffect(() => {
    // List inspection can precede graphics. Replay once; inspect/clear own later selections.
    if (
      sceneCreated &&
      selected &&
      (selected === view?.player.id || view?.entities.some((entity) => entity.id === selected))
    )
      scene.current?.select(selected);
  }, [sceneCreated]);
  useEffect(() => {
    scene.current?.setPerceptionOptions({
      vision: visionGuide,
      hearing: hearingGuide,
    });
  }, [worldVisible, sceneCreated, sceneError, visionGuide, hearingGuide]);
  useEffect(() => {
    scene.current?.setTargeting(targeting && connected && !tabPaused && !choosingActionSubject);
  }, [
    targeting,
    connected,
    tabPaused,
    worldVisible,
    sceneCreated,
    sceneError,
    choosingActionSubject,
  ]);
  useEffect(() => {
    if (
      targetingMode.current &&
      (!targetingAllowed.current ||
        !view ||
        targetingMode.current !== equippedTargetIdentity(view) ||
        (targetingRead.current &&
          !view.entities.some((row) => row.id === targetingRead.current?.targetId)))
    )
      setTargetMode(false);
  }, [view, tabPaused, connected, picker, choosingActionSubject]);
  useEffect(
    () => () => {
      targetingRead.current?.controller.abort();
      targetingRead.current = null;
      targetingMode.current = null;
    },
    [],
  );
  useEffect(() => {
    scene.current?.setCaptionOptions({
      enabled: true,
      onMissedCaptions: missedCaptions.report,
      paused: captionsPaused,
      readingScale: captionReadingScale,
      uiScale: scale,
      reducedMotion: reduce,
      occlusions: captionOcclusions,
    });
  }, [
    worldVisible,
    tabPaused,
    sceneCreated,
    sceneError,
    captionsPaused,
    captionReadingScale,
    scale,
    reduce,
    captionOcclusions,
  ]);
  useEffect(
    () => () => {
      scene.current?.destroy();
    },
    [],
  );
  useEffect(() => {
    const dismiss = (e: PointerEvent) => {
      if (
        currentPicker.current &&
        !(e.target as HTMLElement).closest(
          '#contextMenu,[role="tooltip"],.ol-select-popover,.ol-pullout-popover,.ol-modal-overlay,.ol-editor',
        )
      ) {
        setPicker(null);
        if (e.button === 0 && e.target === canvas.current) {
          e.preventDefault();
          e.stopPropagation();
        }
      }
    };
    window.addEventListener('pointerdown', dismiss, true);
    return () => window.removeEventListener('pointerdown', dismiss, true);
  }, []);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.defaultPrevented || e.isComposing || isPaused() || modalOwnsInput()) return;
      if (e.key === 'Escape') {
        if (e.repeat) return;
        // Child popups own the first Escape. Ordinary retained panels keep their
        // drafts and reading position while the Game menu opens above them.
        if (document.querySelector('[role="listbox"], [role="menu"]')) return;
        e.preventDefault();
        if (choosingActionSubject) {
          finishActionSubject();
        } else if (picker) {
          closePicker();
        } else if (targeting) {
          setTargetMode(false);
          e.preventDefault();
        } else if (panelVisible('game')) hide('game');
        else if (view) show('game');
        return;
      }
      if (choosingActionSubject) return;
      if (uiOwnsShortcut(e) || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.shiftKey && e.code === actionInput.attackMode) {
        if (!view || !connected || e.repeat) return;
        e.preventDefault();
        attack.toggle();
        return;
      }
      if (e.shiftKey && (e.code === 'KeyS' || e.code === 'KeyA')) {
        if (!view || !connected || e.repeat) return;
        e.preventDefault();
        setWorldIntent({
          mode: e.code === 'KeyS' ? 'speak' : 'act',
          owner: JSON.stringify([view.worldId, view.saveTimeline, view.player.id]),
        });
        setPicker(null);
        return;
      }
      if (!e.shiftKey && e.key.toLowerCase() === 't') {
        if (!view || picker || !connected || e.repeat) return;
        e.preventDefault();
        if (!view.player.equippedTargetItem) {
          notify('Equip an item with a targeting use first.');
          return;
        }
        setTargetMode(!targetingMode.current);
        return;
      }
      if (e.shiftKey && (e.code === 'BracketRight' || e.code === 'BracketLeft')) {
        if (!view || picker) return;
        e.preventDefault();
        if (e.repeat) return;
        if (view.access?.timeSpeeds) {
          const timeSpeeds = view.access.timeSpeeds;
          const speed =
            e.code === 'BracketRight'
              ? timeSpeeds.find((value) => value > view.clock.speed)
              : [...timeSpeeds].reverse().find((value) => value < view.clock.speed);
          if (speed !== undefined) void changeSpeed(speed);
        }
        return;
      }
      if (choosingActionSubject || e.repeat) return;
      const ids: Record<string, PanelId> = {
        i: 'inventory',
        c: 'character',
        k: 'crafting',
        m: 'map',
        b: 'building',
        v: 'nearby',
        j: 'journal',
      };
      const id = ids[e.key.toLowerCase()];
      if (id) {
        e.preventDefault();
        toggle(id);
      }
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  });
  async function pause() {
    if (
      !view?.access?.canPauseWorld ||
      !connected ||
      pausePending ||
      view.clock.pauseReason === 'maintenance'
    )
      return;
    setPausePending(true);
    try {
      const r = await setWorldPaused(!view.clock.paused);
      if (!r.ok) notify(r.message);
      accept(await getState());
    } catch (e) {
      notify(String(e));
    } finally {
      setPausePending(false);
    }
  }
  async function changeSpeed(speed: number) {
    if (!view || !connected || speedPending) return;
    setSpeedPending(true);
    try {
      const r = await post('/api/control', { speed });
      if (!r.ok) notify(r.message);
      accept(await getState());
    } catch (e) {
      notify(String(e));
    } finally {
      setSpeedPending(false);
    }
  }
  function run(a: CatalogueAction, dispatchCommand?: (action: ActionOption) => Promise<ApiResult>) {
    if (a.intent.kind === 'command')
      void (dispatchCommand ?? command)({
        id: a.id,
        label: a.label,
        enabled: a.enabled,
        command: a.intent.command,
        reason: a.reason,
      });
    else if (a.intent.kind === 'work-batch' && a.enabled && view) {
      setWorkBatchEntry({
        id: a.id,
        owner: taskScope(view),
        label: a.label,
        selection: a.intent.selection,
      });
      setActivityEntry(undefined);
      show('activity');
      setPicker(null);
    } else if (a.intent.kind === 'activity' && a.targetId && a.enabled) {
      openActivity({
        familyId: a.intent.family,
        targetId: a.targetId,
        label: a.label,
        description: a.description,
      });
    } else if (a.intent.kind === 'compose') {
      if (a.intent.mode === 'invention') invent();
      else {
        const targetId = a.intent.npcId ?? '';
        talk(targetId);
        const preference = a.intent.preference,
          scope = latest.current?.access?.scope;
        if (preference && scope) {
          const request = {};
          speechPreferenceRequest.current = request;
          setSpeechPreferenceNotice({
            scope,
            targetId,
            message: 'Changing the shortcut preference…',
          });
          void command({
            id: `${a.id}:preference`,
            label: a.label,
            enabled: true,
            command: preference,
          })
            .then((result) => {
              if (
                speechPreferenceRequest.current !== request ||
                latest.current?.access?.scope !== scope
              )
                return;
              setSpeechPreferenceNotice({
                scope,
                targetId,
                message: result.ok ? 'Shortcut preference updated.' : result.message,
              });
            })
            .catch((error) => {
              if (
                speechPreferenceRequest.current !== request ||
                latest.current?.access?.scope !== scope
              )
                return;
              setSpeechPreferenceNotice({
                scope,
                targetId,
                message: `The shortcut preference result is unconfirmed. ${String(error)}`,
              });
            });
        }
      }
    }
  }
  function browseActions(
    context: ActionContext,
    opener: Element,
    item?: { id: string; name: string },
  ) {
    const bounds = opener.getBoundingClientRect();
    const subject =
      context.targetId === latest.current?.player.id
        ? latest.current && playerEntity(latest.current)
        : latest.current?.entities.find((row) => row.id === context.targetId);
    openPicker({
      context,
      point: { x: bounds.right, y: bounds.top },
      entity: subject ?? null,
      browse: true,
      item,
      opener,
    });
  }
  async function revive(entity: EntityView) {
    if (!connected) return notify('Reconnect to the world.');
    try {
      const result = await post('/api/god/act', {
        action: 'revive',
        targetId: entity.id,
        requestId: crypto.randomUUID(),
        expectedRevision: entity.bodyRevision,
      });
      notify(result.message);
      if (result.ok) setPicker(null);
    } catch (reason) {
      notify(String(reason));
    }
  }
  async function enableCognition(entity: EntityView) {
    if (!connected) return notify('Reconnect to the world.');
    try {
      const result = await post('/api/god/act', {
        action: 'enable-cognition',
        targetId: entity.id,
      });
      notify(result.message);
      if (result.ok) setPicker(null);
    } catch (reason) {
      notify(String(reason));
    }
  }
  function characterGodControls(target: EntityView) {
    if (!view?.godMode) {
      if (!view || target.kind !== 'actor') return undefined;
      const access = view.access;
      const ownPerson = target.id === view.player.id;
      const inspectMind =
        access?.canInspectMind && !ownPerson ? () => openMind(target.id) : undefined;
      const editPerson =
        access?.canEditPersonMemory && (ownPerson || access.canInspectMind)
          ? (opener: HTMLElement) =>
              setGodEditors((current) => [
                ...current,
                {
                  id: crypto.randomUUID(),
                  type: 'person-memory',
                  actorId: target.id,
                  opener,
                  scope: access.scope,
                },
              ])
          : undefined;
      return inspectMind || editPerson ? { inspectMind, editPerson } : undefined;
    }
    return {
      revive,
      enableCognition,
      ...(target.kind === 'actor'
        ? {
            editPerson: (opener: HTMLElement) =>
              setGodEditors((current) => [
                ...current,
                {
                  id: crypto.randomUUID(),
                  type: 'person' as const,
                  actorId: target.id,
                  opener,
                },
              ]),
            ...(view.godTools?.familyLabel
              ? {
                  familyLabel: view.godTools.familyLabel,
                  editFamily: () =>
                    setGodEditors((current) => [
                      ...current,
                      { id: crypto.randomUUID(), type: 'family', actorId: target.id },
                    ]),
                }
              : {}),
            inspectMind: () => openMind(target.id),
          }
        : {}),
    };
  }
  async function spawn(
    type: string,
    position: { x: number; y: number; z: number; surfaceId: string },
  ) {
    const opened = currentPicker.current;
    const result = await creation.create({
      kind: 'environment',
      body: { type, position },
      label: `Create ${view?.godTools?.spawnOptions.find((option) => option.id === type)?.label ?? type}`,
      destinationLabel: `On the selected ground at ${position.x.toFixed(1)}, ${position.z.toFixed(1)}.`,
    });
    if (result) {
      notify(result.message);
      if (result.ok && currentPicker.current === opened) setPicker(null);
    }
  }
  async function createPerson(
    position: { x: number; y: number; z: number; surfaceId: string },
    draft: PersonDraft,
  ) {
    const result = await creation.create({
      kind: 'person',
      body: { position, ...draft },
      label: `Create ${draft.name}`,
      destinationLabel: `On the selected ground at ${position.x.toFixed(1)}, ${position.z.toFixed(1)}.`,
    });
    if (result?.ok) notify(result.message);
    return result;
  }
  function openItemCreation(value: NonNullable<typeof itemCreation>) {
    if (!creation.openEntry()) return;
    setCreationEntryScope(creation.key);
    setPersonPosition(null);
    setItemCreation(value);
  }
  function closeCreationRecovery() {
    creation.hide();
    setItemCreation(null);
    setPersonPosition(null);
    setPicker(null);
  }
  const title = (id: PanelId) => {
    const trade =
      id === 'trade'
        ? view?.entities.find((person) => person.id === tradeTarget)?.trade
        : undefined;
    if (trade) return itemTradeTitle(trade);
    return id === 'activity' && activityEntry
      ? activityEntry.label
      : id === 'nearby' && choosingActionSubject
        ? 'Choose a subject'
        : id === 'intelligence' && intelligenceSelection
          ? `${intelligenceSelection.actorName ?? 'World agent'} request`
          : panelInfo[id].title;
  };
  function actionBrowser(
    picker: PickerContext,
    presentation: 'context' | 'inspection' = 'context',
    visible = true,
  ) {
    if (!view) return null;
    return (
      <ActionPicker
        key={JSON.stringify([presentation, picker.context, picker.point])}
        createItem={(definitionId, position) => {
          openItemCreation({ definitionId, target: { position } });
          setPicker(null);
        }}
        presentation={presentation}
        visible={visible}
        picker={{
          ...picker,
          entity: picker.entity
            ? (view.entities.find((entity) => entity.id === picker.entity?.id) ?? null)
            : null,
        }}
        view={view}
        connected={connected}
        close={closePicker}
        run={(action) => run(action, picker.dispatchCommand)}
        invent={canUseWorldAgent ? invent : undefined}
        inspect={inspect}
        onTrade={(entity) => {
          setTradeTarget(entity.id);
          setPicker(null);
          show('trade');
        }}
        openContainer={(entity) => openContainer(entity, picker.opener)}
        openActivity={openActivity}
        compose={(mode) => {
          const targetId = picker.context.itemId ?? picker.context.targetId;
          setWorldIntent({
            mode,
            owner: JSON.stringify([view.worldId, view.saveTimeline, view.player.id]),
            ...(targetId &&
            targetId !== view.player.id &&
            (mode === 'act' || !!picker.entity?.canTalk)
              ? {
                  targetId:
                    mode === 'speak'
                      ? (picker.entity?.communicationReference ?? targetId)
                      : targetId,
                  label: picker.item?.name ?? picker.entity?.name,
                  possession: !!picker.context.itemId,
                }
              : {}),
          });
          setPicker(null);
        }}
        revive={(target) => void revive(target)}
        enableCognition={(target) => void enableCognition(target)}
        spawn={(type, position) => void spawn(type, position)}
        createPerson={(position) => {
          setPicker(null);
          if (!creation.openEntry()) return;
          setCreationEntryScope(creation.key);
          setItemCreation(null);
          setPersonPosition(position);
        }}
      />
    );
  }
  function content(id: PanelId) {
    if (!view) return null;
    // Quiet pause leaves the player's reading place mounted. Each reader owns
    // request cancellation and privacy loss; inactive control never permits writes.
    const visible =
      connected &&
      ((id === 'events' && eventsQuick) ||
        panelVisible(id) ||
        (id === 'agent' && panelVisible('crafting') && craftingSection === 'invention') ||
        (id === 'inventory' && panelVisible('character')));
    const props = {
      view,
      connected,
      command,
    };
    switch (id) {
      case 'trade': {
        const person = view.entities.find((entity) => entity.id === tradeTarget);
        return person?.trade ? (
          <ItemTrade
            key={person.trade.scope}
            showHeading={false}
            trade={person.trade}
            view={view}
            connected={connected}
            visible={visible}
            command={(action) => tradeOperations.dispatch(action, person.trade!.scope)}
            recovery={tradeOperations}
            endingRecovery={tradeEndOperations}
            onNegotiationTarget={registerTradeNegotiation}
            inventoryRequestKeys={[
              inventoryCommandKey(
                view.access?.commandRecoveryScope,
                view.worldId,
                view.player.id,
                view.saveTimeline,
              ),
              tradeRequestKey,
            ].filter((key): key is string => !!key)}
          />
        ) : (
          <>
            <EmptyState title="This person is no longer available for trade">
              Look at them again to review current offers.
            </EmptyState>
            <TradeCommandStatus recovery={tradeOperations} connected={connected} />
          </>
        );
      }
      case 'map':
        return <MapWorkspace view={view} visible={visible} />;
      case 'skills':
        return (
          <Section title="Skills">
            {view.player.practice.length ? (
              view.player.practice.map((progress) => (
                <article key={progress.id}>
                  <h3>{progress.name}</h3>
                  <strong>{progress.rankLabel}</strong>
                  <p>{progress.progressText}</p>
                  <p>
                    {progress.scope} {progress.effect}
                  </p>
                  <details>
                    <summary>
                      {progress.evidenceHeading} ({progress.evidence.length})
                    </summary>
                    <ul>
                      {progress.evidence.map((evidence, index) => (
                        <li key={evidence.occurrenceId}>
                          {progress.evidenceItemTemplate
                            .replaceAll('{number}', String(index + 1))
                            .replaceAll('{description}', evidence.description)}
                        </li>
                      ))}
                    </ul>
                  </details>
                </article>
              ))
            ) : (
              <EmptyState title="No practiced skills yet" />
            )}
          </Section>
        );
      case 'time':
        return view.access?.timeSpeeds ? (
          <>
            <DaylightDial clock={view.clock} />
            <SegmentedControl
              label="Time speed"
              options={view.access.timeSpeeds.map((n) => ({ value: String(n), label: `${n}×` }))}
              value={String(view.clock.speed)}
              disabled={!connected || speedPending}
              onChange={(value) => void changeSpeed(Number(value))}
            />
          </>
        ) : (
          <EmptyState title="Time debugging requires God mode" />
        );
      case 'inventory':
        return (
          <>
            <ContainerOpening state={containerOpening} paused={view.clock.paused} />
            <Inventory
              {...props}
              tradeCommand={(action, scope) => tradeOperations.dispatch(action, scope)}
              tradeRecovery={tradeOperations}
              tradeEndingRecovery={tradeEndOperations}
              tradeRequestKey={tradeRequestKey}
              narrow={narrow}
              showHeading={false}
              onNegotiationTarget={registerTradeNegotiation}
              onTalkAbout={talkAbout}
              chooseWork={(item) => {
                if (!item.workBatch) return;
                setWorkBatchEntry({
                  id: `meal:${item.id}`,
                  owner: taskScope(view),
                  label: item.workBatch.label,
                  selection: item.workBatch.selection,
                });
                setActivityEntry(undefined);
                show('activity');
              }}
              browseActions={(item, opener, dispatchCommand) => {
                const bounds = opener.getBoundingClientRect();
                openPicker({
                  context: {
                    itemId: item.id,
                    inventoryGroup: item.group?.token,
                    quantity: item.availableQuantity,
                  },
                  browse: true,
                  item: { id: item.id, name: item.name },
                  point: { x: bounds.right, y: bounds.top },
                  entity: null,
                  opener,
                  dispatchCommand,
                });
              }}
              command={(action, request) => command(action, request, 'inventory')}
              openContainer={containerOpening.openContainer}
              bagWindowHost={bagWindowHost}
              bagWindowsVisible={!tabPaused && !showEntry && !choosingActionSubject && !targeting}
              bagSheetVisible={bagSheetShowing}
              onActivateBagWindow={activateBagWindow}
              onBagWindowsEmpty={() => setBagSheetVisible(false)}
              onShowBelongings={showBelongings}
              visible={panelVisible('character')}
              addItem={() => openItemCreation({ target: { actorId: view.player.id } })}
              contextMenu={(item, point, opener, dispatchCommand) =>
                openPicker({
                  context: {
                    itemId: item.id,
                    inventoryGroup: item.group?.token,
                    quantity: item.availableQuantity,
                  },
                  item: { id: item.id, name: item.name },
                  point,
                  entity: null,
                  opener,
                  dispatchCommand,
                })
              }
            />
          </>
        );
      case 'activity':
        return (
          <>
            <WorkBatches
              key={taskScope(view)}
              view={view}
              connected={connected}
              visible={panelVisible('activity')}
              entry={workBatchEntry?.owner === taskScope(view) ? workBatchEntry : undefined}
              operations={workBatchOperations}
              stopOperations={stopOperations}
              resolutionRevision={workBatchResolution}
              close={() => setWorkBatchEntry(undefined)}
            />
            {workBatchEntry?.owner !== taskScope(view) && (
              <CampActivity
                view={view}
                connected={connected}
                command={(action, request) => command(action, request, 'activity')}
                entry={activityEntry}
                visible={connected && panelVisible('activity')}
              />
            )}
          </>
        );
      case 'crafting':
        return (
          <>
            <div className="ol-crafting-section" hidden={craftingSection !== 'recipes'}>
              <Crafting
                {...props}
                operations={workBatchOperations}
                resolutionRevision={workBatchResolution}
                visible={visible && craftingSection === 'recipes'}
                inventionLabel={canUseWorldAgent ? 'Invention' : 'Saved invention requests'}
                openInventions={() => setCraftingSection('invention')}
                browseRecipe={(recipeId, opener) => browseActions({ recipeId }, opener)}
              />
            </div>
            <div className="ol-crafting-section" hidden={craftingSection !== 'invention'}>
              <Button variant="quiet" icon="ui.back" onPress={() => setCraftingSection('recipes')}>
                Back to recipes
              </Button>
              {content('agent')}
            </div>
          </>
        );
      case 'building':
        return (
          <Construction
            key={taskScope(view)}
            view={view}
            connected={connected}
            visible={panelVisible('building')}
            command={command}
            placement={(controls: ConstructionPlacement | null) => {
              scene.current?.setConstructionPlacement(controls);
              setPlacingConstruction(!!controls);
            }}
            preview={(shapes, valid, transform) =>
              scene.current?.setConstructionPreview(shapes, valid, transform)
            }
          />
        );
      case 'character':
        return (
          <div className="ol-main-character-grid">
            <section>
              <Character
                {...props}
                key={taskScope(view)}
                visible={visible}
                actionSubject={actionSubject}
                actionEntry={actionEntry}
                conditionEntry={conditionEntry}
                workEntry={workEntry}
                chooseActionSubject={chooseActionSubject}
                clearActionSubject={() => setActionSubject(null)}
                godControls={characterGodControls(playerEntity(view))}
                openActivity={() => openActivity()}
                openMind={() => openMind(view.player.id)}
              />
            </section>
            <section id="inventoryPanel" aria-label="Your belongings">
              {content('inventory')}
            </section>
          </div>
        );
      case 'nearby':
        return (
          <>
            <p className="ol-meta">
              {choosingActionSubject
                ? 'Choose the exact subject for your action. This does not act or move your character.'
                : 'Within your character’s sight. Select a name to look closer, or right-click for actions.'}
            </p>
            {choosingActionSubject && (
              <Button onPress={() => finishActionSubject(playerEntity(view))}>
                Choose {view.player.name} (you)
              </Button>
            )}
            {!view.entities.length && (
              <EmptyState title="Nothing else in view">
                Only currently visible objects appear here.
              </EmptyState>
            )}
            <NearbyEntities
              entities={view.entities}
              select={selectNearby}
              contextMenu={nearbyContextMenu}
            />
          </>
        );
      case 'agent':
      case 'world-editor':
      case 'world-inspection':
        if (id === 'world-inspection' && !view.godMode) {
          return canInspectWorld ? (
            <WorldInspection
              key={JSON.stringify([view.worldId, view.access?.scope, view.historyEpoch])}
              actorId={view.player.id}
              worldId={view.worldId}
              connected={connected}
              conditionPolicyRevision={conditionPolicyRevision}
            />
          ) : null;
        }
        return (
          <WorldAgent
            mode={id === 'agent' ? 'invent' : id === 'world-editor' ? 'author' : 'inspect'}
            workspaceControl={
              id === 'world-editor'
                ? { expanded: expandedWorkspaces.includes(id), toggle: () => toggleWorkspace(id) }
                : undefined
            }
            conditionPolicyRevision={conditionPolicyRevision}
            onStatusPolicyChanged={() => setConditionPolicyRevision((value) => value + 1)}
            actorId={view.player.id}
            accessScope={view.access?.privateDraftScope ?? view.player.id}
            requestScope={view.access?.scope ?? ''}
            inspectionScope={JSON.stringify([view.access?.scope, view.historyEpoch])}
            allowanceLimitUsd={view.ai.allowanceLimitUsd}
            usage={aiUsage}
            enabled={id === 'world-inspection' ? view.godMode : canUseWorldAgent}
            saveTimeline={view.saveTimeline}
            key={view.worldId}
            worldId={view.worldId}
            recipes={view.recipes}
            browseRecipe={(recipeId, opener) => browseActions({ recipeId }, opener)}
            connected={connected}
            inventionSeed={inventionSeed}
            recoveryRequest={recoveryRequest}
            invent={invent}
            visible={visible}
          />
        );
      case 'ai':
        return (
          <AiSettings
            view={view}
            usage={aiUsage}
            connected={transportReady && !tabPaused}
            visible={visible}
          />
        );
      case 'events':
        return (
          <WorldEvents
            view={view}
            addressPerson={addressPerson}
            inspectEntity={(id) => {
              const target =
                id === view.player.id
                  ? playerEntity(view)
                  : view.entities.find((entity) => entity.id === id);
              if (target) inspect(target);
              else notify('This person or object is not currently in view.');
            }}
            key={eventsReset}
            visible={visible}
            scope={captionScope(view)}
            revision={view.worldEventsRevision}
            type={eventsType}
            onTypeChange={setEventsType}
          />
        );
      case 'journal':
        return (
          <>
            <Journal
              key={taskScope(view)}
              view={view}
              connected={connected}
              tradeRecovery={tradeEndOperations}
              addressPerson={addressPerson}
              inspectEntity={(id) => {
                const entity =
                  id === view.player.id
                    ? playerEntity(view)
                    : view.entities.find((entity) => entity.id === id);
                if (entity) inspect(entity);
                else notify('This person or object is not currently in view.');
              }}
              visible={visible}
              storyRequest={storyRequest}
              plansRequest={plansRequest}
              command={command}
              focus={(point) => {
                const renderer = scene.current;
                if (!renderer) return;
                if (renderer.cameraState().following) renderer.cameraCommand({ type: 'follow' });
                renderer.cameraCommand({ type: 'focus', point });
              }}
            />
          </>
        );
      case 'intelligence':
        return canInspectIntelligence ? (
          <Diagnostics
            key={view.worldId}
            worldId={view.worldId}
            selection={intelligenceSelection}
            onSelect={setIntelligenceSelection}
            visible={visible}
            readScope={view.access?.scope}
          />
        ) : (
          <p>Intelligence diagnostics are unavailable.</p>
        );
      case 'mind':
        return mindId &&
          (view.godMode || view.access?.canInspectMind || mindId === view.player.id) ? (
          <>
            {mindSwitchMessage && <p role="status">{mindSwitchMessage}</p>}
            <Mind
              key={`${taskScope(view)}:${mindId}`}
              actorId={mindId}
              owned={mindId === view.player.id}
              readOnly={!view.godMode && mindId !== view.player.id}
              canEditKnowledge={!!(view.access?.canEditPersonMemory && view.access.canInspectMind)}
              visible={visible}
              onDirtyChange={setMindDirty}
              readScope={view.access?.scope}
              memoryScope={JSON.stringify([
                view.access?.scope,
                view.access?.controlGeneration,
                view.historyEpoch,
              ])}
              evidenceEpoch={view.historyEpoch}
            />
          </>
        ) : null;
      case 'game':
        return (
          <div className="ol-game-menu">
            <header className="ol-game-brand">
              <GameSeal />
              <h1 className="t-wordmark">OPEN LEGEND</h1>
              <strong>{view.presentation.worldName}</strong>
              <p className="ol-caption">Playing as {view.player.name}</p>
            </header>
            <Button className="ol-game-return" variant="primary" onPress={() => hide('game')}>
              Back to the world
            </Button>
            <Section title="Your game">
              {pauseButton}
              <Button onPress={() => openGameTask('nearby')}>In view</Button>
              <Button onPress={(event) => browseActions({ catalogue: true }, event.target)}>
                All actions
              </Button>
              <p role={view.persistence.status === 'error' ? 'alert' : undefined}>
                {view.persistence.message}
              </p>
              {view.access?.canManageSaves && (
                <Button onPress={() => openGameTask('checkpoints')}>Checkpoints</Button>
              )}
              {view.access?.canManageSaves && view.checkpoint && (
                <AssetReleaseControl
                  key={view.checkpoint.recoveryScope}
                  context={view.checkpoint}
                  connected={connected}
                  selected={view.presentationRelease}
                  revision={view.presentationReleaseRevision ?? 0}
                />
              )}
              <Button onPress={() => openGameTask('help')}>Settings & help</Button>
              <Button
                onPress={() => {
                  setSettingsSection('controls');
                  openGameTask('help');
                }}
              >
                Controls
              </Button>
              <Button disabled aria-describedby="gameEncyclopediaHelp">
                Encyclopedia
              </Button>
              <p id="gameEncyclopediaHelp" className="ol-caption">
                Not available yet.
              </p>
              <Button onPress={() => openGameTask('ai')}>Intelligence & allowance</Button>
            </Section>
            <Section title="World opportunities">
              {view.milestones.map((milestone) => (
                <div key={milestone.id} className="ol-game-opportunity">
                  <strong>{milestone.label}</strong>
                  <span>{milestone.done ? 'Reached' : 'Possible beginning'}</span>
                </div>
              ))}
            </Section>
            {canUseWorldAgent && (
              <Section title="Create">
                <Button
                  onPress={() => {
                    setCraftingSection('invention');
                    openGameTask('crafting');
                  }}
                >
                  Invent something
                </Button>
                <p className="ol-caption">
                  Describe an idea, find learned recipes, or revisit a request.
                </p>
              </Section>
            )}
            {(canUseWorldAgent ||
              view.godMode ||
              canInspectWorld ||
              canInspectIntelligence ||
              view.access?.canOperate) && (
              <Section title="World tools">
                {canUseWorldAgent && (
                  <>
                    <Button onPress={() => openGameTask('world-editor')}>World Agent</Button>
                    <p className="ol-caption">
                      Chat about changes to the world, then review and apply them.
                    </p>
                  </>
                )}
                {view.access?.timeSpeeds && (
                  <Button onPress={() => openGameTask('time')}>Time</Button>
                )}
                {canInspectWorld && (
                  <Button onPress={() => openGameTask('world-inspection')}>Inspect world</Button>
                )}
                {canInspectIntelligence && (
                  <Button onPress={() => openGameTask('intelligence')}>
                    Intelligence diagnostics
                  </Button>
                )}
                {view.access?.canOperate && (
                  <a href="/?view=operations" target="_blank" rel="noopener">
                    World operations — opens separately
                  </a>
                )}
              </Section>
            )}
            {view.player.departureNotice && <p>{view.player.departureNotice}</p>}
            <Button busy={loggingOut} onPress={() => void leaveAccount()}>
              Log Out
            </Button>
            {gameError && <p role="alert">{gameError}</p>}
          </div>
        );
      case 'checkpoints':
        return view.access?.canManageSaves && view.checkpoint ? (
          <GameSavesPanel
            key={view.checkpoint.recoveryScope}
            context={view.checkpoint}
            connected={connected}
            visible={visible}
          />
        ) : null;
      case 'help':
        return (
          <Settings
            view={settingsView ?? view}
            canUseWorldAgent={canUseWorldAgent}
            profile={profile}
            section={settingsSection}
            setSection={setSettingsSection}
            theme={theme}
            characterPanelStyles={characterPanel.styles}
            characterPanelStyle={characterPanel.selectedId}
            setCharacterPanelStyle={setCharacterPanelStyle}
            characterPanelLoading={characterPanel.loading}
            characterPanelError={characterPanel.error}
            retryCharacterPanel={characterPanel.retry}
            cameraControls={
              <CameraControls
                embedded
                overlays={{ vision: visionGuide, hearing: hearingGuide }}
                toggleOverlay={(sense) =>
                  sense === 'vision' ? setVisionGuide(!visionGuide) : setHearingGuide(!hearingGuide)
                }
                state={cameraView}
                send={(command) => scene.current?.cameraCommand(command)}
                center={() => scene.current?.center()}
              />
            }
            setTheme={setTheme}
            scale={scale}
            scalePreference={scalePreference}
            setScale={setScalePreference}
            reduce={reduce}
            setReduce={setReduce}
            captionsPaused={captionsPaused}
            setCaptionsPaused={setCaptionsPaused}
            captionReadingScale={captionReadingScale}
            setCaptionReadingScale={setCaptionReadingScale}
            shadowQuality={shadowQuality}
            setShadowQuality={setShadowQuality}
            performance={performance}
            setPerformance={setPerformance}
            browseActions={browseSettingsActions}
            actionInput={actionInput}
            setActionInput={setActionInput}
          />
        );
    }
  }
  const currentWorldIntent =
    view && worldIntent?.owner === JSON.stringify([view.worldId, view.saveTimeline, view.player.id])
      ? worldIntent
      : null;
  const pauseButton = view?.access?.canPauseWorld && (
    <IconButton
      id="pause"
      icon={view.clock.paused ? 'ui.play' : 'ui.pause'}
      label={view.clock.paused ? 'Resume world' : 'Pause world'}
      disabled={!connected || pausePending || view.clock.pauseReason === 'maintenance'}
      pressed={view.clock.paused}
      onPress={() => void pause()}
    />
  );
  const openingOwner = view ? JSON.stringify([view.worldId, view.player.id]) : '';
  const activeCharacterPanel =
    theme === 'gildmoss' &&
    characterPanel.art &&
    view &&
    view.player.attributes.length <= characterPanel.art.layout.needs.rows.length
      ? characterPanel.art
      : undefined;
  const conditionNotices = view && (
    <>
      {(view.player.participation !== 'active' || !view.player.alive) && (
        <p className="ol-caption ol-player-state">
          {view.player.participation === 'inactive'
            ? 'Away from the world'
            : view.player.participation === 'exiting'
              ? 'Preparing to leave'
              : !view.player.alive
                ? 'Life has ended'
                : null}
        </p>
      )}
      {view.persistence.status === 'error' && (
        <p className="ol-save-failure" role="alert">
          {view.persistence.message}
          {view.access?.canManageSaves && (
            <Button size="sm" onPress={() => show('checkpoints')}>
              Open recovery
            </Button>
          )}
        </p>
      )}
    </>
  );
  const openingInformation = view?.presentation.introduction && (
    <div
      className="ol-card ol-opening-information"
      hidden={
        open.length > 0 ||
        inspectors.length > 0 ||
        !!currentWorldIntent ||
        !!picker ||
        !!view.player.death
      }
      key={openingOwner}
    >
      <JadeGlass identity="opening-information" bezel={false} />
      <details
        open={openingDisclosure?.owner === openingOwner ? openingDisclosure.expanded : true}
        onToggle={(event) => {
          const expanded = event.currentTarget.open;
          setOpeningDisclosure((current) =>
            current?.owner === openingOwner && current.expanded === expanded
              ? current
              : { owner: openingOwner, expanded },
          );
        }}
      >
        <summary>Arriving here</summary>
        <p>{view.presentation.introduction}</p>
      </details>
    </div>
  );
  return (
    <WorldClockProvider clock={view?.clock}>
      <canvas
        id="world"
        key={sceneCanvasRevision}
        ref={canvas}
        data-entry-loading={!sceneReady}
        tabIndex={view && sceneReady ? 0 : -1}
        aria-hidden={!view || !sceneReady}
        aria-label={view?.presentation.worldName ?? 'World'}
        inert={tabPaused || !sceneReady}
      />
      <div
        ref={hud}
        className="ol-root ol-hud"
        data-theme={theme}
        data-lighting={
          view && !sunlightAtHour(view.clock.hour, view.clock.daylight).isDay ? 'night' : 'day'
        }
        data-gildmoss-layout="true"
        data-character-panel={activeCharacterPanel?.id}
        data-character-panel-stacked={
          !!activeCharacterPanel &&
          width / scale < characterPanelGeometry(activeCharacterPanel).width + 320
        }
        data-reduce-motion={reduce}
        data-narrow={narrow}
        data-compact={width / scale < 1200}
        data-tight={width / scale < 560}
        data-short={shortHud}
        data-picking={choosingActionSubject}
        style={{ '--ui-scale': scale } as CSSProperties}
        inert={tabPaused && !showEntry}
      >
        {showEntry && (
          <EntryScreen
            status={visibleEntryStatus}
            onRetry={() => {
              if (sceneError) {
                // A failed canvas may still own the lost WebGL context.
                setSceneCanvasRevision((previous) => previous + 1);
                setSceneLoad(null);
                setSceneError('');
                return;
              }
              setEntryStatus({
                kind: 'loading',
                retryLabel:
                  entryStatus.kind === 'forbidden' ? 'Check access again' : 'Retry connection',
              });
              retryEntry.current();
            }}
          />
        )}
        {view && (
          // Keep the last game view and drafts visible through ordinary focus loss.
          // Actual entry/return failures retain their separate retry screen.
          <div className="ol-play-workspace" hidden={showEntry} inert={tabPaused}>
            <div className="ol-gildmoss-overview">
              {activeCharacterPanel ? (
                <CharacterPanel
                  art={activeCharacterPanel}
                  view={view}
                  panelRef={survival}
                  imageFailed={characterPanel.imageFailed}
                  openCondition={() => {
                    setConditionEntry((value) => value + 1);
                    show('character');
                  }}
                  perspectiveLocked={!!cameraView.perspectiveLocked}
                  togglePerspective={() =>
                    scene.current?.cameraCommand({ type: 'perspective-lock' })
                  }
                >
                  <EvasionCooldown evasion={view.player.evasion} />
                  {conditionNotices}
                </CharacterPanel>
              ) : (
                <section ref={survival} className="ol-card ol-survival" aria-label="Your condition">
                  <JadeGlass identity="main:ol-survival:card:2" />
                  <span className="ol-gildmoss-frame" aria-hidden="true" />
                  <div className="ol-survival-name">
                    <TextTooltip text={`Character (C) · ${view.player.name}`}>
                      <Button
                        variant="quiet"
                        className="ol-character-link"
                        aria-label={`Character: ${view.player.name} (C)`}
                        onPress={() => {
                          setConditionEntry((value) => value + 1);
                          show('character');
                        }}
                      >
                        <Portrait art={view.player.portrait} size={64} />
                      </Button>
                    </TextTooltip>
                  </div>
                  <Condition {...view.player} />
                  <EvasionCooldown evasion={view.player.evasion} />
                  <ConditionStatuses
                    view={view}
                    openCondition={() => {
                      setConditionEntry((value) => value + 1);
                      show('character');
                    }}
                  />

                  {conditionNotices}
                </section>
              )}
              {choosingActionSubject && (
                <section className="ol-card ol-subject-picking" aria-label="Choose action subject">
                  <JadeGlass identity="main:ol-subject-picking:card:3" />
                  <strong>Choose a subject</strong>
                  <p>
                    Click an object in the world, or choose from In view. Your action will be
                    prepared for that exact subject.
                  </p>
                  <div>
                    <Button onPress={() => show('nearby')}>In view</Button>
                    <Button onPress={() => finishActionSubject()}>Cancel</Button>
                  </div>
                </section>
              )}
              {!activeCharacterPanel && (
                <div className="ol-gildmoss-lock">
                  <IconButton
                    icon="ui.lock-perspective"
                    label="Lock perspective"
                    pressed={!!cameraView.perspectiveLocked}
                    onPress={() => scene.current?.cameraCommand({ type: 'perspective-lock' })}
                  />
                </div>
              )}
              <div className="ol-gildmoss-corner">
                {' '}
                <DaylightDial clock={view.clock} />
                {view.cartography && (
                  <div>
                    <MapWorkspace
                      view={view}
                      mode="minimap"
                      visible
                      onOpenMap={() => show('map')}
                    />
                    <div className="ol-minimap-place">{view.presentation.locationName}</div>
                  </div>
                )}
              </div>
              <div className="ol-gildmoss-notices">
                <EntryNotice />
                <MaintenanceNotice maintenance={view.maintenance} />
                {openingInformation}
                {view.player.journalReminder && !panelVisible('journal') && (
                  <Button
                    size="sm"
                    variant="quiet"
                    onPress={() => {
                      setPlansRequest((value) => value + 1);
                      show('journal');
                    }}
                  >
                    {view.player.journalReminder.otherDue
                      ? 'Journal reminders'
                      : 'Journal reminder'}
                  </Button>
                )}
                {stopOperations.pending?.status === 'unknown' && (
                  <p role="status">The previous stop is not confirmed yet.</p>
                )}
                {stopOperations.message && <p role="status">{stopOperations.message}</p>}
                {tradeEndOperations.message && <p role="status">{tradeEndOperations.message}</p>}
                {stopChoice && !stopOperations.pending && (
                  <Button
                    size="sm"
                    variant="quiet"
                    disabled={!connected}
                    onPress={() => void command(stopChoice)}
                  >
                    {stopChoice.label}
                  </Button>
                )}
                {tradeEndOperations.pending?.status === 'unknown' && (
                  <p role="status">The offer change is not confirmed yet.</p>
                )}
              </div>
            </div>
            <GildmossHotbar
              visible={!tabPaused && !showEntry}
              view={view}
              connected={connected}
              mode={currentWorldIntent?.mode}
              attackMode={attack.mode}
              toggleAttack={attack.toggle}
              intent={(mode) => {
                setWorldIntent({
                  mode,
                  owner: JSON.stringify([view.worldId, view.saveTimeline, view.player.id]),
                });
                setPicker(null);
              }}
              show={show}
              game={() => toggle('game')}
              browse={(item, opener) => browseActions({ itemId: item.id }, opener, item)}
            />
            <div className="ol-events-quick">
              {eventsQuick ? (
                <section className="ol-card ol-events-quick-panel" aria-label="Events quick view">
                  <JadeGlass identity="main:ol-events-quick-panel:card:4" />
                  <header>
                    <strong>Events</strong>
                    <IconButton
                      icon="ui.minus"
                      label="Minimize events"
                      onPress={() => setEventsQuick(false)}
                    />
                  </header>
                  <div>{content('events')}</div>
                  <Button variant="quiet" onPress={() => show('journal')}>
                    Open Journal
                  </Button>
                </section>
              ) : (
                <IconButton
                  icon="ui.events"
                  label="Events quick view"
                  onPress={() => setEventsQuick(true)}
                />
              )}
            </div>
            {narrow && (open.length > 0 || inspectors.length > 0) && (
              <div
                className="ol-mobile-tabs"
                data-single={open.length + Number(inspectors.length > 0) === 1 ? 'true' : undefined}
                role="toolbar"
                aria-label="Open panels"
              >
                {open.map((id) => (
                  <Button
                    key={id}
                    size="sm"
                    variant={!inspectorSheetVisible && id === open.at(-1) ? 'primary' : 'quiet'}
                    onPress={() => show(id)}
                  >
                    {panelInfo[id].title}
                  </Button>
                ))}
                {raisedInspector && (
                  <Button
                    size="sm"
                    variant={inspectorSheetVisible ? 'primary' : 'quiet'}
                    onPress={() => showInspector(raisedInspector)}
                  >
                    Inspect
                  </Button>
                )}
              </div>
            )}
            {(['left', 'right', 'game'] as const).map((side) => (
              <div
                key={side}
                className={`ol-dock ol-dock-${side}`}
                data-side={side === 'game' ? 'right' : side}
              >
                {(Object.keys(panelInfo) as PanelId[])
                  .filter(
                    (id) =>
                      id !== 'inventory' &&
                      id !== 'agent' &&
                      (side === 'game'
                        ? id === 'game'
                        : id !== 'game' && panelInfo[id].side === side),
                  )
                  .map((id) => (
                    <div
                      key={id}
                      className="ol-panel-slot"
                      data-main-workspace={mainWorkspaces.includes(id) ? '' : undefined}
                      data-expanded-workspace={expandedWorkspaces.includes(id) ? '' : undefined}
                      hidden={!panelVisible(id)}
                      style={{ order: open.indexOf(id) }}
                      onPointerDownCapture={(event) => {
                        // A portaled bag keeps Inventory as its React parent, not
                        // as its visual window. Do not lower it through that ancestor.
                        if ((event.target as Element).closest('[data-bag-window]')) return;
                        if (id !== 'game') {
                          setActiveInspector(null);
                          setBagSheetVisible(false);
                        }
                      }}
                      onFocusCapture={(event) => {
                        if ((event.target as Element).closest('[data-bag-window]')) return;
                        if (id !== 'game') {
                          setActiveInspector(null);
                          setBagSheetVisible(false);
                        }
                      }}
                    >
                      <Panel
                        title={title(id)}
                        titleArtwork={
                          id === 'world-editor' ? (
                            <Icon name="ui.agent" size={24} />
                          ) : id === 'trade' ? (
                            <Portrait
                              art={
                                view.entities.find((person) => person.id === tradeTarget)?.portrait
                              }
                              head
                              size={40}
                            />
                          ) : undefined
                        }
                        titleDetails={
                          id === 'world-editor' ? <Tag tone="highlight">God mode</Tag> : undefined
                        }
                        tabs={
                          mainWorkspaces.includes(id) ? (
                            <MainPanelTabs
                              selected={mainDestination(id)}
                              show={show}
                              mapAvailable={!!view.cartography}
                            />
                          ) : undefined
                        }
                        id={id === 'nearby' ? 'nearbyPanel' : `${id}Panel`}
                        wide={panelInfo[id].wide}
                        draggable={!narrow && !mainWorkspaces.includes(id)}
                        resizable={!narrow && id === 'intelligence'}
                        workspace={
                          !mainWorkspaces.includes(id) &&
                          [
                            'inventory',
                            'agent',
                            'world-inspection',
                            'journal',
                            'events',
                            'character',
                            'mind',
                          ].includes(id)
                            ? {
                                expanded: expandedWorkspaces.includes(id),
                                width: workspaceWidth,
                                onToggle: () => toggleWorkspace(id),
                              }
                            : undefined
                        }
                        footer={
                          id === aimPanel &&
                          view.player.action?.controls &&
                          !view.player.action.execution ? (
                            <AimControls
                              action={view.player.action}
                              connected={connected}
                              controlling={!!view.access?.controlling}
                              command={(choice) => void command(choice)}
                            />
                          ) : undefined
                        }
                        onClose={() => hide(id)}
                        onBack={
                          id === 'intelligence' && intelligenceSelection
                            ? () => setIntelligenceSelection(null)
                            : undefined
                        }
                        backLabel={id === 'intelligence' ? 'Intelligence' : 'In view'}
                      >
                        {id === 'agent' ||
                        id === 'world-editor' ||
                        id === 'world-inspection' ||
                        id === 'building' ||
                        (id === 'activity' && activityOpened) ||
                        retainedPanels.includes(id) ||
                        open.includes(id)
                          ? content(id)
                          : null}
                      </Panel>
                    </div>
                  ))}
              </div>
            ))}
            <div
              ref={setBagWindowHost}
              className="ol-bag-window-host"
              style={{
                zIndex:
                  bagSheetVisible && !panelVisible('game') ? 'calc(var(--z-sheet) + 2)' : undefined,
              }}
            />
            <div
              className="ol-inspectors"
              style={{
                zIndex:
                  activeInspector && !panelVisible('game') ? 'calc(var(--z-sheet) + 2)' : undefined,
              }}
            >
              {inspectors.map(({ id, slot }, index) => {
                const inspected = inspectedEntities.get(id);
                const raised = raisedInspector === id;
                return (
                  <div
                    key={`${taskScope(view)}:${id}`}
                    className="ol-inspector-slot"
                    data-inspector-id={id}
                    data-person={inspected?.kind === 'actor' || undefined}
                    hidden={narrow && (!raised || !inspectorSheetVisible)}
                    style={
                      {
                        '--inspector-offset': `${(slot % 5) * 24}px`,
                        zIndex: raised ? inspectors.length : index,
                      } as CSSProperties
                    }
                    onPointerDownCapture={() => {
                      setBagSheetVisible(false);
                      setActiveInspector(id);
                    }}
                    onFocusCapture={() => {
                      setBagSheetVisible(false);
                      setActiveInspector(id);
                    }}
                  >
                    <Panel
                      title={inspected?.identity?.knownName ?? inspected?.name ?? 'Out of sight'}
                      titleArtwork={
                        inspected?.kind === 'actor' ? (
                          <Portrait art={inspected.portrait} size={narrow ? 48 : 64} />
                        ) : undefined
                      }
                      titleDetails={
                        inspected?.kind === 'actor' ? (
                          <div className="ol-person-identity-line">
                            <NicknameEditor
                              entity={inspected}
                              view={view}
                              connected={connected}
                              compact
                            />
                            {inspected.description && (
                              <p className="ol-caption">{inspected.description}</p>
                            )}
                          </div>
                        ) : undefined
                      }
                      draggable={!narrow}
                      avoidOverlap
                      tabs={
                        narrow && inspectors.length > 1 ? (
                          <div className="ol-inspector-switch">
                            <SelectField
                              label="Open inspections"
                              value={id}
                              options={inspectorOptions}
                              onChange={showInspector}
                            />
                          </div>
                        ) : undefined
                      }
                      onClose={() => closeInspector(id)}
                    >
                      {inspected ? (
                        <EntityDetail
                          entity={inspected}
                          visible={!narrow || (raised && inspectorSheetVisible)}
                          view={view}
                          connected={connected}
                          godControls={characterGodControls(inspected)}
                          actionBrowser={null}
                        />
                      ) : (
                        <EmptyState title="No longer in sight">
                          Look at this person or object again to inspect it.
                        </EmptyState>
                      )}
                    </Panel>
                  </div>
                );
              })}
            </div>
            <div
              className="ol-world-controls"
              data-bounded={narrow && open.length === 0 ? '' : undefined}
            >
              {view.player.action?.controls && !view.player.action.execution && !aimPanel && (
                <div className="ol-card ol-aim-status">
                  <JadeGlass identity="main:ol-aim-status:card:5" />
                  <AimControls
                    action={view.player.action}
                    connected={connected}
                    controlling={!!view.access?.controlling}
                    command={(choice) => void command(choice)}
                  />
                </div>
              )}
              <div className="ol-execution-controls">
                <AttackControls
                  controller={attack}
                  view={view}
                  connected={connected}
                  inView={() => show('nearby')}
                />
              </div>
            </div>
            <div hidden={tabPaused}>
              <Narrator
                key={JSON.stringify([
                  view.worldId,
                  view.saveTimeline,
                  view.player.id,
                  view.player.life,
                  view.access?.privateDraftScope,
                  view.historyEpoch,
                ])}
                item={view.narrator}
                readingScale={captionReadingScale}
                reducedMotion={
                  reduce === true ||
                  (reduce !== false && matchMedia('(prefers-reduced-motion: reduce)').matches)
                }
                paused={view.clock.paused || tabPaused}
                onReadStory={readStory}
              />
            </div>
            {!tabPaused && performance && <FpsCounter renderer={scene} />}
            {!tabPaused && picker && !creation.visible && actionBrowser(picker)}
            <WorldComposer
              notice={notice}
              chooseTarget={(id) =>
                setWorldIntent({
                  mode: currentWorldIntent?.mode ?? 'act',
                  owner: JSON.stringify([view.worldId, view.saveTimeline, view.player.id]),
                  ...(id
                    ? {
                        targetId: id,
                        label: view.entities.find((entity) => entity.id === id)?.name,
                      }
                    : {}),
                })
              }
              clearRecipient={() => {
                setWorldIntent({
                  mode: 'speak',
                  owner: JSON.stringify([view.worldId, view.saveTimeline, view.player.id]),
                });
              }}
              preferenceNotice={
                speechPreferenceNotice?.scope === view.access?.scope &&
                speechPreferenceNotice?.targetId === worldIntent?.targetId
                  ? speechPreferenceNotice?.message
                  : undefined
              }
              key={JSON.stringify([
                view.worldId,
                view.saveTimeline,
                view.player.id,
                view.player.life,
              ])}
              view={view}
              connected={connected}
              intent={currentWorldIntent}
              portalTarget={tradeNegotiation?.element}
              negotiationPerson={tradeNegotiation?.person}
              visible={!tabPaused && !picker}
              close={() => {
                setWorldIntent(null);
                canvas.current?.focus();
              }}
              setup={() => show('ai')}
              changeAddressee={(targetId, label) =>
                setWorldIntent((current) => (current ? { ...current, targetId, label } : null))
              }
            />
            {!tabPaused &&
              view.godMode &&
              itemCreation &&
              creationEntryScope === creation.key &&
              !creation.visible && (
                <ItemCreationModal
                  key={`item:${creation.key}`}
                  options={view.godTools?.itemOptions ?? []}
                  target={itemCreation.target}
                  targetLabel={
                    'actorId' in itemCreation.target
                      ? itemCreation.target.actorId === view.player.id
                        ? view.player.name
                        : view.entities.find(
                            (entity) =>
                              entity.id ===
                              ('actorId' in itemCreation.target
                                ? itemCreation.target.actorId
                                : undefined),
                          )?.name
                      : undefined
                  }
                  initialDefinitionId={itemCreation.definitionId}
                  enabled={creation.enabled}
                  close={() => setItemCreation(null)}
                  create={async (definitionId, quantity) => {
                    const target = itemCreation.target;
                    const result = await creation.create({
                      kind: 'item',
                      body: { definitionId, quantity, destination: target },
                      label: `Create ${quantity} ${view.godTools?.itemOptions.find((option) => option.id === definitionId)?.label ?? definitionId}`,
                      destinationLabel:
                        'actorId' in target
                          ? `In ${target.actorId === view.player.id ? view.player.name : (view.entities.find((entity) => entity.id === target.actorId)?.name ?? 'the selected character')}’s inventory.`
                          : `On the selected ground at ${target.position.x.toFixed(1)}, ${target.position.z.toFixed(1)}.`,
                    });
                    if (result?.ok) notify(result.message);
                    return result;
                  }}
                />
              )}
            {!tabPaused &&
              personPosition &&
              view.godMode &&
              creationEntryScope === creation.key &&
              !creation.visible && (
                <PersonCreationModal
                  key={`person:${creation.key}`}
                  position={personPosition}
                  traits={view.godTools?.traits ?? []}
                  appearanceFamilies={view.godTools?.appearanceFamilies ?? []}
                  outfitOptions={view.godTools?.outfitOptions}
                  enabled={creation.enabled}
                  create={(draft) => createPerson(personPosition, draft)}
                  close={() => setPersonPosition(null)}
                />
              )}
            {!tabPaused && view.godMode && creation.visible && (
              <CreationRecoveryModal
                key={creation.key}
                recovery={creation}
                close={closeCreationRecovery}
                resolved={(result) => {
                  notify(result.message);
                  closeCreationRecovery();
                }}
              />
            )}
            {!tabPaused &&
              godEditors.map((editor) =>
                editor.type === 'person-memory' ? (
                  view.access?.canEditPersonMemory &&
                  editor.scope === view.access.scope &&
                  (editor.actorId === view.player.id || view.access.canInspectMind) && (
                    <PersonMemoryEditor
                      key={editor.id}
                      actorId={editor.actorId}
                      opener={editor.opener}
                      close={() =>
                        setGodEditors((current) => current.filter((item) => item.id !== editor.id))
                      }
                    />
                  )
                ) : !view.godMode ? null : editor.type === 'family' ? (
                  <FamilyEditor
                    title={view.godTools?.familyLabel ?? 'Relationships'}
                    key={editor.id}
                    actorId={editor.actorId}
                    close={() =>
                      setGodEditors((current) => current.filter((item) => item.id !== editor.id))
                    }
                  />
                ) : editor.type === 'person' ? (
                  <PersonEditor
                    key={editor.id}
                    actorId={editor.actorId}
                    opener={editor.opener}
                    traits={view.godTools?.traits ?? []}
                    close={() =>
                      setGodEditors((current) => current.filter((item) => item.id !== editor.id))
                    }
                    openWorldEvents={(opener) =>
                      setGodEditors((current) => [
                        ...current,
                        { id: crypto.randomUUID(), type: 'world-events', opener },
                      ])
                    }
                  />
                ) : (
                  <WorldEventsEditor
                    key={editor.id}
                    opener={editor.opener}
                    close={() =>
                      setGodEditors((current) => current.filter((item) => item.id !== editor.id))
                    }
                  />
                ),
              )}
          </div>
        )}
        <div
          id="toast"
          role="status"
          className="ol-toast"
          hidden={!notice || (!!currentWorldIntent && !tabPaused && !picker)}
        >
          {notice}
        </div>
        {targeting && (
          <div className="ol-targeting-hint" role="status">
            {targetingPending ? 'Checking' : 'Use'} {view?.player.equippedTargetItem?.name}: click a
            target.
            <Button size="sm" onPress={() => setTargetMode(false)}>
              Cancel · Esc
            </Button>
          </div>
        )}
        {view && (
          <CaptionGapNotice
            missed={missedCaptions.value}
            scope={captionScope(view)}
            enabled={true}
            onOpen={() => {
              setEventsType('speech');
              setEventsReset((value) => value + 1);
              show('events');
              // Opening history hides this notice; keep keyboard focus in the opened history.
              requestAnimationFrame(() =>
                document
                  .querySelector<HTMLElement>(
                    '#eventsPanel .ol-event-filters button[aria-pressed="true"]',
                  )
                  ?.focus(),
              );
            }}
            onDismiss={() => {
              missedCaptions.clear();
              canvas.current?.focus();
            }}
          />
        )}
        {!transportReady && view && !tabPaused && sceneReady && (
          <div id="connection" role="status" className="ol-connection ol-card">
            <JadeGlass identity="main:ol-connection:card:6" />
            Connection interrupted. Reconnecting to your saved world…
          </div>
        )}
      </div>
      {hover && !picker && !tabPaused && sceneReady && (
        <WorldHover
          primaryAction={
            hover.primary && primaryAction.preview?.targetId === hover.entity.id
              ? primaryAction.preview
              : undefined
          }
          key={hover?.entity.id}
          name={hover.entity.name}
          point={hover.point}
          contents={view?.entities.find((entity) => entity.id === hover.entity.id)?.contents}
        />
      )}
      {view && tabPaused && tab.blocked && (
        <TabResumeDialog
          busy={tab.resuming}
          loggingOut={tab.loggingOut}
          error={tab.error}
          resume={() => void tab.enter((next) => accept(next, true), true)}
          logout={() => void tab.logout()}
        />
      )}
      {view?.player.death && (
        <div className="ol-play-workspace" inert={tabPaused}>
          <DeathNotice
            view={view}
            command={command}
            reviewFreshWorld={() => {
              setRecoveryRequest(crypto.randomUUID());
              openGameTask('world-editor');
            }}
          />
        </div>
      )}
      {showFocusPause && (
        <ModalOverlay
          className="ol-root ol-focus-pause"
          data-theme={theme}
          style={{ '--ui-scale': scale } as CSSProperties}
          isOpen
          isKeyboardDismissDisabled
        >
          <Modal>
            <Dialog className="ol-focus-pause-message" aria-label="Click the game to return.">
              Click the game to return.
            </Dialog>
          </Modal>
        </ModalOverlay>
      )}
      {!tabPaused && !lethalReview && <AttackReticle controller={attack} />}
      {lethalReview && !tabPaused && (
        <LethalAttackDialog
          review={lethalReview.review}
          busy={lethalBusy}
          cancel={() => {
            if (lethalReview.timedAttack || lethalReview.action.command.execution)
              attack.cancelReview(
                lethalReview.review.id,
                lethalReview.action.command.aimId ?? lethalReview.action.command.expectedActionId,
              );
            else
              void command({
                id: `cancel-review:${lethalReview.review.id}`,
                label: 'Cancel attack',
                enabled: true,
                command: {
                  type: 'cancel',
                  lethalReviewId: lethalReview.review.id,
                  expectedActionId:
                    lethalReview.action.command.aimId ??
                    lethalReview.action.command.expectedActionId,
                },
              });
            setLethalReview(null);
          }}
          confirm={() => void confirmLethalAttack()}
        />
      )}
    </WorldClockProvider>
  );
}
function ApplicationScope() {
  const [generation, setGeneration] = useState(0);
  const [entryFailure, setEntryFailure] = useState<'signed-out' | 'forbidden'>();
  const [operations, setOperations] = useState(
    () => new URLSearchParams(location.search).get('view') === 'operations',
  );
  const resetApplication = useCallback(() => {
    setEntryFailure(undefined);
    setGeneration((value) => value + 1);
  }, []);
  const authenticationRejected = useCallback((failure: 'signed-out' | 'forbidden') => {
    setEntryFailure(failure);
    setGeneration((value) => value + 1);
  }, []);
  const openOperations = useCallback(() => setOperations(true), []);
  const tab = useTabControl();
  // One gradient-definition owner also serves the characterless operations workspace.
  return (
    <>
      <IconDefinitions />
      {operations ? (
        <OperationsConsole />
      ) : (
        <App
          key={generation}
          resetApplication={resetApplication}
          entryFailure={entryFailure}
          authenticationRejected={authenticationRejected}
          onCharacterless={openOperations}
          tab={tab}
        />
      )}
    </>
  );
}
// Font downloads cannot be cancelled through FontFaceSet. Choose one stable
// per-entry family set after the finite wait, so late success cannot swap text.
const interfaceFontsReady = new Promise<boolean>((resolve) => {
  const timeout = setTimeout(() => resolve(false), 5000);
  void Promise.all([
    document.fonts.load('600 20px Gelasio'),
    document.fonts.load('italic 400 20px Gelasio'),
    document.fonts.load('500 14px Figtree'),
    document.fonts.load('italic 500 14px Figtree'),
  ]).then(
    (faces) => {
      clearTimeout(timeout);
      resolve(faces.every((loaded) => loaded.length > 0));
    },
    () => {
      clearTimeout(timeout);
      resolve(false);
    },
  );
});
await Promise.all([
  iconCatalogReady,
  gildmossKitReady,
  interfaceFontsReady.then((ready) => {
    document.documentElement.dataset.interfaceFonts = ready ? 'ready' : 'fallback';
  }),
]);
createRoot(document.getElementById('app')!).render(<ApplicationScope />);
