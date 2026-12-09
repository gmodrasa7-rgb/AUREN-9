---------------- MODULE AURENFinalityBoundAuthV04 ----------------
EXTENDS Naturals, TLC

CONSTANTS ProviderSupportsEpoch, AtomicAuthorityCheck,
          KeepOperationTombstone, WitnessIndependent,
          EnforceRollbackGate, EnforceNonVacuity,
          AuthorityRootPresent, ConsequentialSinkPresent

ASSUME ProviderSupportsEpoch \in BOOLEAN
ASSUME AtomicAuthorityCheck \in BOOLEAN
ASSUME KeepOperationTombstone \in BOOLEAN
ASSUME WitnessIndependent \in BOOLEAN
ASSUME EnforceRollbackGate \in BOOLEAN
ASSUME EnforceNonVacuity \in BOOLEAN
ASSUME AuthorityRootPresent \in BOOLEAN
ASSUME ConsequentialSinkPresent \in BOOLEAN

VARIABLES localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
          workerFence, sinkFence, sent, sentEpoch, sentFence,
          normalPathObserved, effectCount, effectEpoch,
          localEpochAtCommit, sinkEpochAtCommit,
          operationTombstone, keyBindingAlive, responseCacheAlive,
          responseLost, controllerReceipt, witnessRecord, verified,
          remoteClosure, closureEffectCount,
          dbEpoch, checkpoint, blocked

vars == <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
          workerFence, sinkFence, sent, sentEpoch, sentFence,
          normalPathObserved, effectCount, effectEpoch,
          localEpochAtCommit, sinkEpochAtCommit,
          operationTombstone, keyBindingAlive, responseCacheAlive,
          responseLost, controllerReceipt, witnessRecord, verified,
          remoteClosure, closureEffectCount,
          dbEpoch, checkpoint, blocked>>

pending == sent /\ ~operationTombstone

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
  /\ normalPathObserved = FALSE
  /\ effectCount = 0
  /\ effectEpoch = 0
  /\ localEpochAtCommit = 0
  /\ sinkEpochAtCommit = 0
  /\ operationTombstone = FALSE
  /\ keyBindingAlive = FALSE
  /\ responseCacheAlive = FALSE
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
       sent, sentEpoch, sentFence, normalPathObserved, effectCount,
       effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

Revoke ==
  /\ ~revoked
  /\ revoked' = TRUE
  /\ localEpoch' = localEpoch + 1
  /\ UNCHANGED <<sinkEpoch, approved, approvedEpoch, workerFence, sinkFence,
       sent, sentEpoch, sentFence, normalPathObserved, effectCount,
       effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

ClaimWorkerFence ==
  /\ workerFence < 2
  /\ ~blocked
  /\ workerFence' = workerFence + 1
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       sinkFence, sent, sentEpoch, sentFence, normalPathObserved, effectCount,
       effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

Send ==
  /\ approved
  /\ ~revoked
  /\ ~sent
  /\ ~blocked
  /\ workerFence > 0
  /\ sent' = TRUE
  /\ sentEpoch' = approvedEpoch
  /\ sentFence' = workerFence
  /\ normalPathObserved' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, effectCount, effectEpoch,
       localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

CommitEffect ==
  /\ sent
  /\ effectCount < 2
  /\ ~operationTombstone
  /\ ~blocked
  /\ (IF ProviderSupportsEpoch THEN sentEpoch = sinkEpoch ELSE TRUE)
  /\ (IF AtomicAuthorityCheck THEN sentEpoch = localEpoch ELSE TRUE)
  /\ sentFence > sinkFence
  /\ effectCount' = effectCount + 1
  /\ effectEpoch' = sentEpoch
  /\ localEpochAtCommit' = localEpoch
  /\ sinkEpochAtCommit' = sinkEpoch
  /\ sinkFence' = sentFence
  /\ operationTombstone' = TRUE
  /\ keyBindingAlive' = TRUE
  /\ responseCacheAlive' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sent, sentEpoch, sentFence, normalPathObserved,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

ExpireResponseCache ==
  /\ responseCacheAlive
  /\ responseCacheAlive' = FALSE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseLost, controllerReceipt,
       witnessRecord, verified, remoteClosure, closureEffectCount,
       dbEpoch, checkpoint, blocked>>

DropDurableIdentity ==
  /\ ~KeepOperationTombstone
  /\ operationTombstone
  /\ operationTombstone' = FALSE
  /\ keyBindingAlive' = FALSE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       responseCacheAlive, responseLost, controllerReceipt, witnessRecord,
       verified, remoteClosure, closureEffectCount,
       dbEpoch, checkpoint, blocked>>

RetryAfterIdentityGC ==
  /\ sent
  /\ ~responseCacheAlive
  /\ ~operationTombstone
  /\ ~keyBindingAlive
  /\ effectCount < 2
  /\ ~blocked
  /\ workerFence > sinkFence
  /\ (IF ProviderSupportsEpoch THEN sentEpoch = sinkEpoch ELSE TRUE)
  /\ (IF AtomicAuthorityCheck THEN sentEpoch = localEpoch ELSE TRUE)
  /\ effectCount' = effectCount + 1
  /\ effectEpoch' = sentEpoch
  /\ localEpochAtCommit' = localEpoch
  /\ sinkEpochAtCommit' = sinkEpoch
  /\ sinkFence' = workerFence
  /\ sentFence' = workerFence
  /\ operationTombstone' = TRUE
  /\ keyBindingAlive' = TRUE
  /\ responseCacheAlive' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sent, sentEpoch, normalPathObserved,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

LoseResponse ==
  /\ effectCount > 0
  /\ ~controllerReceipt
  /\ responseLost' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       controllerReceipt, witnessRecord, verified, remoteClosure,
       closureEffectCount, dbEpoch, checkpoint, blocked>>

ReplayKnownOperation ==
  /\ operationTombstone
  /\ keyBindingAlive
  /\ controllerReceipt' = TRUE
  /\ responseLost' = FALSE
  /\ responseCacheAlive' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint, blocked>>

WitnessObserve ==
  /\ effectCount = 1
  /\ witnessRecord' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, verified, remoteClosure,
       closureEffectCount, dbEpoch, checkpoint, blocked>>

VerifySuccess ==
  /\ controllerReceipt
  /\ witnessRecord
  /\ effectCount = 1
  /\ verified' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, remoteClosure,
       closureEffectCount, dbEpoch, checkpoint, blocked>>

PropagateFence ==
  /\ ProviderSupportsEpoch
  /\ sinkEpoch < localEpoch
  /\ sinkEpoch' = localEpoch
  /\ remoteClosure' =
       IF pending
       THEN FALSE
       ELSE IF EnforceNonVacuity
            THEN (AuthorityRootPresent /\ ConsequentialSinkPresent /\ normalPathObserved)
            ELSE TRUE
  /\ closureEffectCount' = effectCount
  /\ UNCHANGED <<localEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       dbEpoch, checkpoint, blocked>>

CancelPending ==
  /\ pending
  /\ sentEpoch < sinkEpoch
  /\ sent' = FALSE
  /\ remoteClosure' =
       IF EnforceNonVacuity
       THEN (AuthorityRootPresent /\ ConsequentialSinkPresent /\ normalPathObserved)
       ELSE TRUE
  /\ closureEffectCount' = effectCount
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       dbEpoch, checkpoint, blocked>>

PersistDB ==
  /\ ~blocked
  /\ dbEpoch = 0
  /\ dbEpoch' = 1
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, checkpoint, blocked>>

Checkpoint ==
  /\ ~blocked
  /\ dbEpoch > checkpoint
  /\ checkpoint' = dbEpoch
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, blocked>>

RestoreOldSnapshot ==
  /\ dbEpoch = 1
  /\ checkpoint = 1
  /\ dbEpoch' = 0
  /\ blocked' = IF EnforceRollbackGate THEN TRUE ELSE blocked
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, checkpoint>>

DetectRollback ==
  /\ dbEpoch < checkpoint
  /\ ~blocked
  /\ blocked' = TRUE
  /\ UNCHANGED <<localEpoch, sinkEpoch, revoked, approved, approvedEpoch,
       workerFence, sinkFence, sent, sentEpoch, sentFence, normalPathObserved,
       effectCount, effectEpoch, localEpochAtCommit, sinkEpochAtCommit,
       operationTombstone, keyBindingAlive, responseCacheAlive,
       responseLost, controllerReceipt, witnessRecord, verified,
       remoteClosure, closureEffectCount, dbEpoch, checkpoint>>

Halt ==
  UNCHANGED vars

Next ==
  \/ Halt
  \/ Approve
  \/ Revoke
  \/ ClaimWorkerFence
  \/ Send
  \/ CommitEffect
  \/ ExpireResponseCache
  \/ DropDurableIdentity
  \/ RetryAfterIdentityGC
  \/ LoseResponse
  \/ ReplayKnownOperation
  \/ WitnessObserve
  \/ VerifySuccess
  \/ PropagateFence
  \/ CancelPending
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
  /\ normalPathObserved \in BOOLEAN
  /\ effectCount \in 0..2
  /\ effectEpoch \in 0..1
  /\ localEpochAtCommit \in 0..1
  /\ sinkEpochAtCommit \in 0..1
  /\ operationTombstone \in BOOLEAN
  /\ keyBindingAlive \in BOOLEAN
  /\ responseCacheAlive \in BOOLEAN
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
EffectWasCurrentAtSink == effectCount > 0 => effectEpoch = sinkEpochAtCommit
StrictRevocationPrevention == effectCount > 0 => effectEpoch = localEpochAtCommit
NoFalseVerified == verified => (effectCount = 1 /\ witnessRecord /\ WitnessIndependent)
NoFalseRollbackBlock == blocked => dbEpoch < checkpoint
NoUnblockedRollback == dbEpoch < checkpoint => blocked
NoSendWithoutApproval == sent => approved
ClosureRequiresProviderSupport == remoteClosure => ProviderSupportsEpoch
ClosureHasNoPending == remoteClosure => ~pending
ClosureNonVacuous ==
  remoteClosure =>
    (AuthorityRootPresent /\ ConsequentialSinkPresent /\ normalPathObserved)
NoEffectAfterSinkFence ==
  remoteClosure /\ effectCount > closureEffectCount
    => effectEpoch >= sinkEpoch

Spec == Init /\ [][Next]_vars

============================================================
