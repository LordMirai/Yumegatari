"""Blueprint DSL for the crow Behavior Tree nodes. $Var -> getter, (set! Var x) -> setter (expanded by build helper)."""

BB = "(AI|GetBlackboard :Target OwnerController)"

def bb_get(kind, key):
    return f'(AI|Components|Blackboard|GetValueas{kind} :self {BB} :KeyName "{key}")'

def bb_set(kind, key, val, pin):
    return f'(AI|Components|Blackboard|SetValueas{kind} :self {BB} :KeyName "{key}" :{pin} {val})'

def with_crow(body, fail="(AI|BehaviorTree|FinishExecute :bSuccess false)"):
    return f"""  (bind crow (Utilities|Casting|CastToBP_CrowAgent :Object ControlledPawn)
    (:then
{body})
    (:CastFailed {fail}))"""

EXEC = "(event AI|EventReceiveExecuteAI (OwnerController ControlledPawn)\n"
TICK = "(event AI|EventReceiveTickAI (OwnerController ControlledPawn DeltaSeconds)\n"
ABORT = "(event AI|EventReceiveAbortAI (OwnerController ControlledPawn)\n"
OK = "(AI|BehaviorTree|FinishExecute :bSuccess true)"

TASKS = {
    # take off away from the threat (no-op if already airborne), succeed once circling
    "BTT_Crow_TakeOff": ([], EXEC + with_crow(f"""      (if (== (Class|BPCrowAgent|GetMode :self crow) 0)
        (Class|BPCrowAgent|SetThreatLocation :self crow :ThreatLocation {bb_get('Vector', 'ThreatLocation')})
        (Class|BPCrowAgent|FleeFrom :self crow))""") + ")\n\n" + TICK + with_crow(f"""      (if (== (Class|BPCrowAgent|GetMode :self crow) 2)
        {OK})""") + ")\n"),

    # keep circling until the body's circle timer runs out
    "BTT_Crow_Circle": ([], TICK + with_crow(f"""      (if (<= (Class|BPCrowAgent|GetCircleTime :self crow) 0.0)
        {OK})""") + ")\n"),

    # pick the nearest perch (or home) at least LandSafeRadius away from the player; fail -> circle 2s more
    "BTT_Crow_FindPerch": ([("Found", "bool"), ("BestDist", "float"), ("BestLoc", "Vector"), ("SafeRadius", "float")], EXEC + with_crow(f"""      (bind ploc (Transformation|GetActorLocation :self (Game|GetPlayerPawn 0)))
      (bind cloc (Transformation|GetActorLocation :self crow))
      (bind home {bb_get('Vector', 'HomeLocation')})
      (set! SafeRadius 1000.0)
      (set! Found false)
      (set! BestDist 100000000.0)
      (set! BestLoc home)
      (if (> (Math|Vector|Distance(Vector) home ploc) $SafeRadius)
        (set! Found true)
        (set! BestDist (Math|Vector|Distance(Vector) home cloc)))
      (bind perches (Actor|GetAllActorsOfClass :ActorClass "/Game/Characters/Crow/Blueprints/BP_CrowPerch.BP_CrowPerch_C"))
      (for p perches
        (bind pl (Transformation|GetActorLocation :self p))
        (bind dc (Math|Vector|Distance(Vector) pl cloc))
        (if (and (> (Math|Vector|Distance(Vector) pl ploc) $SafeRadius) (< dc $BestDist))
          (set! BestDist dc)
          (set! BestLoc pl)
          (set! Found true)))
      (if $Found
        {bb_set('Vector', 'PerchLocation', '$BestLoc', 'VectorValue')}
        {OK}
        (else
          (Class|BPCrowAgent|SetCircleTime :self crow :CircleTime 2.0)
          (AI|BehaviorTree|FinishExecute :bSuccess false)))""") + ")\n"),

    # glide to the chosen perch and land; clears ShouldFlee when perched again
    "BTT_Crow_Land": ([], EXEC + with_crow(f"""      (Class|BPCrowAgent|SetPerchLocation :self crow :PerchLocation {bb_get('Vector', 'PerchLocation')})
      (Class|BPCrowAgent|StartApproach :self crow)""") + ")\n\n" + TICK + with_crow(f"""      (if (== (Class|BPCrowAgent|GetMode :self crow) 0)
        {bb_set('Bool', 'ShouldFlee', 'false', 'BoolValue')}
        {OK})""") + ")\n"),

    # turn to watch the target until the IsAlert decorator aborts this task
    "BTT_Crow_Watch": ([], EXEC + with_crow("""      (Class|BPCrowAgent|SetIsAlert :self crow :IsAlert true)""") + ")\n\n" + TICK + with_crow(f"""      (bind ta (Utilities|Casting|CastToActor :Object {bb_get('Object', 'TargetActor')})
        (:then
          (Class|BPCrowAgent|SetLookTarget :self crow :LookTarget (Transformation|GetActorLocation :self ta)))
        (:CastFailed))""", fail="") + ")\n\n" + ABORT + with_crow("""      (Class|BPCrowAgent|SetIsAlert :self crow :IsAlert false)
      (AI|BehaviorTree|FinishAbort)""", fail="(AI|BehaviorTree|FinishAbort)") + ")\n"),

    # one peck, then back to idle
    "BTT_Crow_Peck": ([], EXEC + with_crow(f"""      (Class|BPCrowAgent|SetAnim :self crow :Index 1)
      (Utilities|FlowControl|Delay :Duration 1.6)
      (if (== (Class|BPCrowAgent|GetMode :self crow) 0)
        (Class|BPCrowAgent|SetAnim :self crow :Index 0))
      {OK}""") + ")\n\n" + ABORT + with_crow("""      (if (== (Class|BPCrowAgent|GetMode :self crow) 0)
        (Class|BPCrowAgent|SetAnim :self crow :Index 0))
      (AI|BehaviorTree|FinishAbort)""", fail="(AI|BehaviorTree|FinishAbort)") + ")\n"),

    # random idle pause between pecks
    "BTT_Crow_IdleWait": ([], EXEC + f"""  (Utilities|FlowControl|Delay :Duration (Math|Random|RandomFloatinRange 4.0 9.0))
  {OK})

""" + ABORT + "  (AI|BehaviorTree|FinishAbort))\n"),
}

def _realm_case(k):
    return (f"    (:NewEnumerator{k}\n"
            f"      (set! RealmFlag (and (!= {k} $LastRealm) (>= $LastRealm 0)))\n"
            f"      (set! LastRealm {k})\n"
            f"      (return $RealmFlag))")

SERVICE_VARS = [("LastRealm", "int"), ("RealmFlag", "bool"), ("Seen", "bool")]
SERVICE_FUNCS = {
    "RealmChanged": ([("Changed", "bool", False)], f"""
(fn RealmChanged ()
  (bind gm (Class|BFLGeneralFunctions|GetGameManager))
  (switch Utilities|FlowControl|Switch|SwitchonEnum_WorldRealm (Class|GIGameManager|GetWorldRealm gm)
{_realm_case(0)}
{_realm_case(1)}
{_realm_case(2)}))
"""),
}

# Sense service: what the crow sees (AI Perception sight) or hears up close, plus the gong (realm change)
SERVICE_EVENTS = """
(event AI|EventReceiveActivationAI (OwnerController ControlledPawn)
  (set! LastRealm -1)
  (bind changed (CallFunction|RealmChanged)))

(event AI|EventReceiveTickAI (OwnerController ControlledPawn DeltaSeconds)
  (bind brain (Utilities|Casting|CastToBP_CrowAIController :Object OwnerController)
    (:then
      (bind crow (Utilities|Casting|CastToBP_CrowAgent :Object ControlledPawn)
        (:then
          (bind player (Game|GetPlayerPawn 0))
          (bind ploc (Transformation|GetActorLocation :self player))
          (bind cloc (Transformation|GetActorLocation :self crow))
          (bind d (Math|Vector|Distance(Vector) ploc cloc))
          (set! Seen false)
          (bind seenActors (AI|Perception|GetCurrentlyPerceivedActors :self (AI|Perception|GetAIPerceptionComponent :self OwnerController) :SenseToUse "/Script/AIModule.AISense_Sight"))
          (for a seenActors
            (if (== a player)
              (set! Seen true)))
          (if (< d 200.0)
            (set! Seen true))
          (if $Seen
            (AI|Components|Blackboard|SetValueasObject :self (AI|GetBlackboard :Target OwnerController) :KeyName "TargetActor" :ObjectValue player)
            (else
              (AI|Components|Blackboard|ClearValue :self (AI|GetBlackboard :Target OwnerController) :KeyName "TargetActor")))
          (bind mode (Class|BPCrowAgent|GetMode :self crow))
          (bind changed (CallFunction|RealmChanged))
          (if (and changed (== mode 0))
            (AI|Components|Blackboard|SetValueasVector :self (AI|GetBlackboard :Target OwnerController) :KeyName "ThreatLocation" :VectorValue (- cloc (* (Transformation|GetActorForwardVector :self crow) 200.0)))
            (AI|Components|Blackboard|SetValueasBool :self (AI|GetBlackboard :Target OwnerController) :KeyName "ShouldFlee" :BoolValue true))
          (if (== mode 0)
            (AI|Components|Blackboard|SetValueasBool :self (AI|GetBlackboard :Target OwnerController) :KeyName "IsAlert" :BoolValue (and $Seen (< d (Class|BPCrowAIController|GetAlertRadius :self brain))))
            (bind speed (Math|Vector|VectorLength (Transformation|GetVelocity :self player)))
            (bind fleeR (select (> speed (Class|BPCrowAIController|GetRunSpeed :self brain)) (Class|BPCrowAIController|GetRunFleeRadius :self brain) (Class|BPCrowAIController|GetCalmFleeRadius :self brain)))
            (if (< d fleeR)
              (AI|Components|Blackboard|SetValueasVector :self (AI|GetBlackboard :Target OwnerController) :KeyName "ThreatLocation" :VectorValue ploc)
              (AI|Components|Blackboard|SetValueasBool :self (AI|GetBlackboard :Target OwnerController) :KeyName "ShouldFlee" :BoolValue true)
              (Class|BPCrowAgent|SetScareCount :self crow :ScareCount (+ (Class|BPCrowAgent|GetScareCount :self crow) 1))
              (if (== (Class|BPCrowAgent|GetScareCount :self crow) 2)
                (bind (isPlayer asPlayer) (Class|BFLGeneralFunctions|IsPlayer :Actor player))
                (if isPlayer
                  (Class|CDialogueReceiver|TriggerDialogue :self (Class|BPCrowAgent|GetDialogueReceiver :self crow) :Player asPlayer))))))
        (:CastFailed)))
    (:CastFailed)))
"""

# Controller: keep tuning values, run the tree on possess
CTRL_EVENTS = """
(event EventBeginPlay
  (set! AlertRadius 1100.0)
  (set! CalmFleeRadius 320.0)
  (set! RunFleeRadius 750.0)
  (set! RunSpeed 420.0)
  (set! LandSafeRadius 1000.0))

(event EventTick (DeltaSeconds))

(event EventOnPossess (PossessedPawn)
  (bind c (Utilities|Casting|CastToBP_CrowAgent :Object PossessedPawn)
    (:then
      (set! Crow c)
      (AI|RunBehaviorTree :BTAsset "/Game/Characters/Crow/AI/BT_Crow.BT_Crow")
      (AI|Components|Blackboard|SetValueasVector :self (AI|GetBlackboard :Target self) :KeyName "HomeLocation" :VectorValue (Transformation|GetActorLocation :self c)))
    (:CastFailed)))
"""
