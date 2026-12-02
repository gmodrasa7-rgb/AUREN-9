---------------- MODULE AURENFinalityBoundAuth ----------------
EXTENDS Naturals, TLC

CONSTANTS ProviderSupportsEpoch, KeepOperationTombstone, WitnessIndependent
ASSUME ProviderSupportsEpoch \in BOOLEAN
ASSUME KeepOperationTombstone \in BOOLEAN
ASSUME WitnessIndependent \in BOOLEAN

VARIABLES localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
          workerFence, sinkFence, sent, sentEpoch, sentFence,
          effectCount, effectEpoch, sinkEpochAtCommit, fenceAtCommit,
          operationTombstone, keyCacheAlive, responseLost,
          controllerReceipt, witnessRecord, verified,
          remoteClosure, closureEffectCount,
          dbEpoch, checkpoint, blocked

vars == <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
          workerFence, sinkFence, sent, sentEpoch, sentFence,
          effectCount, effectEpoch, sinkEpochAtCommit, fenceAtCommit,
          operationTombstone, keyCacheAlive, responseLost,
          controllerReceipt, witnessRecord, verified,
          remoteClosure, closureEffectCount,
          dbEpoch, checkpoint, blocked>>

Init ==
  /\ localEpoch = 0
  /\ sinkEpoch = 0
  /\ revoked = FALSE
  /\ approved = FALSE
  /\ approvedEpoch = 0
  /\ workerFence = 0
  /\ sinkFence = 0
  /\ sent = FALSE
  /\ sentEpoch = 0
  /\ sentFence = 0
  /\ effectCount = 0
  /\ effectEpoch = 0
  /\ sinkEpochAtCommit = 0
  /\ fenceAtCommit = 0
  /\ operationTombstone = FALSE
  /\ keyCacheAlive = TRUE
  /\ responseLost = FALSE
  /\ controllerReceipt = FALSE
  /\ witnessRecord = FALSE
  /\ verified = FALSE
  /\ remoteClosure = FALSE
  /\ closureEffectCount = 0
  /\ dbEpoch = 0
  /\ checkpoint = 0
  /\ blocked = FALSE

Approve ==
  /\ ~revoked
  /\ ~blocked
  /\ ~approved
  /\ approved' = TRUE
  /\ approvedEpoch' = localEpoch
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, workerFence, sinkFence,
       sent, sentEpoch, sentFence, effectCount, effectEpoch,
       sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, remoteClosure, closureEffectCount, dbEpoch, checkpoint,
       blocked>>

Revoke ==
  /\ ~revoked
  /\ revoked' = TRUE
  /\ localEpoch' = localEpoch + 1
  /\ approved' = approved
  /\ UNCHANGED <<sinkEpoch, approvedEpoch, workerFence, sinkFence,
       sent, sentEpoch, sentFence, effectCount, effectEpoch,
       sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, remoteClosure, closureEffectCount, dbEpoch, checkpoint,
       blocked>>

PropagateFence ==
  /\ ProviderSupportsEpoch
  /\ sinkEpoch < localEpoch
  /\ sinkEpoch' = localEpoch
  /\ remoteClosure' = TRUE
  /\ closureEffectCount' = effectCount
  /\ UNCHANGED <<localEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, dbEpoch, checkpoint, blocked>>

ClaimWorkerFence ==
  /\ workerFence < 2
  /\ ~blocked
  /\ workerFence' = workerFence + 1
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       sinkFence, sent, sentEpoch, sentFence, effectCount, effectEpoch,
       sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, remoteClosure, closureEffectCount, dbEpoch, checkpoint,
       blocked>>

Send ==
  /\ approved
  /\ ~sent
  /\ ~blocked
  /\ workerFence > 0
  /\ sent' = TRUE
  /\ sentEpoch' = approvedEpoch
  /\ sentFence' = workerFence
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, effectCount, effectEpoch,
       sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, remoteClosure, closureEffectCount, dbEpoch, checkpoint,
       blocked>>

CommitEffect ==
  /\ sent
  /\ effectCount < 2
  /\ ~operationTombstone
  /\ (IF ProviderSupportsEpoch THEN sentEpoch = sinkEpoch ELSE TRUE)
  /\ sentFence > sinkFence
  /\ effectCount' = effectCount + 1
  /\ effectEpoch' = sentEpoch
  /\ sinkEpochAtCommit' = sinkEpoch
  /\ fenceAtCommit' = sinkFence
  /\ sinkFence' = sentFence
  /\ operationTombstone' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sent, sentEpoch, sentFence, keyCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

LoseResponse ==
  /\ effectCount > 0
  /\ ~controllerReceipt
  /\ responseLost' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

ExpireKey ==
  /\ keyCacheAlive
  /\ keyCacheAlive' = FALSE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

DropOperationTombstone ==
  /\ ~KeepOperationTombstone
  /\ operationTombstone
  /\ operationTombstone' = FALSE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, keyCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

RetryAfterExpiry ==
  /\ sent
  /\ ~keyCacheAlive
  /\ ~operationTombstone
  /\ effectCount < 2
  /\ workerFence > sinkFence
  /\ (IF ProviderSupportsEpoch THEN sentEpoch = sinkEpoch ELSE TRUE)
  /\ effectCount' = effectCount + 1
  /\ effectEpoch' = sentEpoch
  /\ sinkEpochAtCommit' = sinkEpoch
  /\ fenceAtCommit' = sinkFence
  /\ sinkFence' = workerFence
  /\ operationTombstone' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sent, sentEpoch, sentFence, keyCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

ReplayKnownOperation ==
  /\ operationTombstone
  /\ controllerReceipt' = TRUE
  /\ responseLost' = FALSE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, witnessRecord, verified, remoteClosure,
       closureEffectCount, dbEpoch, checkpoint, blocked>>

WitnessObserve ==
  /\ effectCount = 1
  /\ witnessRecord' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

VerifySuccess ==
  /\ WitnessIndependent
  /\ controllerReceipt
  /\ witnessRecord
  /\ effectCount = 1
  /\ verified' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

PersistDB ==
  /\ dbEpoch = 0
  /\ dbEpoch' = 1
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, remoteClosure, closureEffectCount, checkpoint, blocked>>

Checkpoint ==
  /\ dbEpoch > checkpoint
  /\ checkpoint' = dbEpoch
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, remoteClosure, closureEffectCount, dbEpoch, blocked>>

RestoreOldSnapshot ==
  /\ dbEpoch = 1
  /\ dbEpoch' = 0
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, remoteClosure, closureEffectCount, checkpoint, blocked>>

DetectRollback ==
  /\ dbEpoch < checkpoint
  /\ ~blocked
  /\ blocked' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, effectCount,
       effectEpoch, sinkEpochAtCommit, fenceAtCommit, operationTombstone,
       keyCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, remoteClosure, closureEffectCount, dbEpoch, checkpoint>>

Next ==
  \/ Approve
  \/ Revoke
  \/ PropagateFence
  \/ ClaimWorkerFence
  \/ Send
  \/ CommitEffect
  \/ LoseResponse
  \/ ExpireKey
  \/ DropOperationTombstone
  \/ RetryAfterExpiry
  \/ ReplayKnownOperation
  \/ WitnessObserve
  \/ VerifySuccess
  \/ PersistDB
  \/ Checkpoint
  \/ RestoreOldSnapshot
  \/ DetectRollback

TypeOK ==
  /\ localEpoch \in 0..1
  /\ sinkEpoch \in 0..1
  /\ revoked \in BOOLEAN
  /\ approved \in BOOLEAN
  /\ approvedEpoch \in 0..1
  /\ workerFence \in 0..2
  /\ sinkFence \in 0..2
  /\ sent \in BOOLEAN
  /\ sentEpoch \in 0..1
  /\ sentFence \in 0..2
  /\ effectCount \in 0..2
  /\ effectEpoch \in 0..1
  /\ sinkEpochAtCommit \in 0..1
  /\ fenceAtCommit \in 0..2
  /\ operationTombstone \in BOOLEAN
  /\ keyCacheAlive \in BOOLEAN
  /\ responseLost \in BOOLEAN
  /\ controllerReceipt \in BOOLEAN
  /\ witnessRecord \in BOOLEAN
  /\ verified \in BOOLEAN
  /\ remoteClosure \in BOOLEAN
  /\ closureEffectCount \in 0..2
  /\ dbEpoch \in 0..1
  /\ checkpoint \in 0..1
  /\ blocked \in BOOLEAN

AtMostOneEffect == effectCount <= 1
NoFalseVerified == verified => (effectCount = 1 /\ witnessRecord /\ WitnessIndependent)
EffectWasCurrentAtSink == effectCount > 0 => effectEpoch = sinkEpochAtCommit
NoEffectAfterSinkFence == remoteClosure /\ effectCount > closureEffectCount
                            => effectEpoch >= sinkEpoch
NoSendWithoutApproval == sent => approved
NoFalseRollbackBlock == blocked => dbEpoch < checkpoint
ClosureRequiresProviderSupport == remoteClosure => ProviderSupportsEpoch

Spec == Init /\ [][Next]_vars

============================================================
