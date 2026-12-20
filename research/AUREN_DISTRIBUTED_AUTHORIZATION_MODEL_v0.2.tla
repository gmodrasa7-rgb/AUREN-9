---------------- MODULE AURENDistributedAuth ----------------
EXTENDS Naturals, TLC

CONSTANT ProviderSupportsEpoch
ASSUME ProviderSupportsEpoch \in BOOLEAN

VARIABLES grant, outbox, revoked, authEpoch, approvedEpoch,
          providerMinEpoch, relayToken, acceptedFence, sent,
          providerAccepted, effects, keyAlive, unknown,
          dbEpoch, checkpoint, blocked

vars == <<grant, outbox, revoked, authEpoch, approvedEpoch,
          providerMinEpoch, relayToken, acceptedFence, sent,
          providerAccepted, effects, keyAlive, unknown,
          dbEpoch, checkpoint, blocked>>

Init ==
  /\ grant = "unused"
  /\ outbox = FALSE
  /\ revoked = FALSE
  /\ authEpoch = 0
  /\ approvedEpoch = 0
  /\ providerMinEpoch = 0
  /\ relayToken = 0
  /\ acceptedFence = 0
  /\ sent = FALSE
  /\ providerAccepted = FALSE
  /\ effects = 0
  /\ keyAlive = TRUE
  /\ unknown = FALSE
  /\ dbEpoch = 0
  /\ checkpoint = 0
  /\ blocked = FALSE

CommitApprovalAndOutbox ==
  /\ grant = "unused" /\ ~revoked /\ ~blocked
  /\ dbEpoch >= checkpoint
  /\ grant' = "consumed"
  /\ outbox' = TRUE
  /\ approvedEpoch' = authEpoch
  /\ dbEpoch' = 1
  /\ UNCHANGED <<revoked, authEpoch, providerMinEpoch, relayToken,
       acceptedFence, sent, providerAccepted, effects, keyAlive,
       unknown, checkpoint, blocked>>

Revoke ==
  /\ ~revoked
  /\ revoked' = TRUE
  /\ authEpoch' = authEpoch + 1
  /\ UNCHANGED <<grant, outbox, approvedEpoch, providerMinEpoch,
       relayToken, acceptedFence, sent, providerAccepted, effects,
       keyAlive, unknown, dbEpoch, checkpoint, blocked>>

PropagateRevocationEpoch ==
  /\ ProviderSupportsEpoch
  /\ providerMinEpoch < authEpoch
  /\ providerMinEpoch' = authEpoch
  /\ UNCHANGED <<grant, outbox, revoked, authEpoch, approvedEpoch,
       relayToken, acceptedFence, sent, providerAccepted, effects,
       keyAlive, unknown, dbEpoch, checkpoint, blocked>>

ClaimRelay ==
  /\ outbox /\ relayToken < 2 /\ ~blocked
  /\ relayToken' = relayToken + 1
  /\ UNCHANGED <<grant, outbox, revoked, authEpoch, approvedEpoch,
       providerMinEpoch, acceptedFence, sent, providerAccepted,
       effects, keyAlive, unknown, dbEpoch, checkpoint, blocked>>

Send ==
  /\ outbox /\ grant = "consumed" /\ ~sent /\ ~blocked
  /\ relayToken > acceptedFence
  /\ approvedEpoch >= providerMinEpoch
  /\ sent' = TRUE
  /\ acceptedFence' = relayToken
  /\ UNCHANGED <<grant, outbox, revoked, authEpoch, approvedEpoch,
       providerMinEpoch, relayToken, providerAccepted, effects,
       keyAlive, unknown, dbEpoch, checkpoint, blocked>>

ProviderApply ==
  /\ sent /\ ~providerAccepted
  /\ providerAccepted' = TRUE
  /\ effects' = effects + 1
  /\ UNCHANGED <<grant, outbox, revoked, authEpoch, approvedEpoch,
       providerMinEpoch, relayToken, acceptedFence, sent,
       keyAlive, unknown, dbEpoch, checkpoint, blocked>>

LoseResponse ==
  /\ providerAccepted /\ ~unknown
  /\ unknown' = TRUE
  /\ UNCHANGED <<grant, outbox, revoked, authEpoch, approvedEpoch,
       providerMinEpoch, relayToken, acceptedFence, sent,
       providerAccepted, effects, keyAlive, dbEpoch, checkpoint, blocked>>

ExpireKey ==
  /\ keyAlive
  /\ keyAlive' = FALSE
  /\ UNCHANGED <<grant, outbox, revoked, authEpoch, approvedEpoch,
       providerMinEpoch, relayToken, acceptedFence, sent,
       providerAccepted, effects, unknown, dbEpoch, checkpoint, blocked>>

Checkpoint ==
  /\ dbEpoch > checkpoint
  /\ checkpoint' = dbEpoch
  /\ UNCHANGED <<grant, outbox, revoked, authEpoch, approvedEpoch,
       providerMinEpoch, relayToken, acceptedFence, sent,
       providerAccepted, effects, keyAlive, unknown, dbEpoch, blocked>>

RestoreOldSnapshot ==
  /\ dbEpoch = 1
  /\ dbEpoch' = 0
  /\ grant' = "unused"
  /\ outbox' = FALSE
  /\ sent' = FALSE
  /\ providerAccepted' = FALSE
  /\ unknown' = FALSE
  /\ UNCHANGED <<revoked, authEpoch, approvedEpoch, providerMinEpoch,
       relayToken, acceptedFence, effects, keyAlive, checkpoint, blocked>>

DetectRollback ==
  /\ dbEpoch < checkpoint /\ ~blocked
  /\ blocked' = TRUE
  /\ UNCHANGED <<grant, outbox, revoked, authEpoch, approvedEpoch,
       providerMinEpoch, relayToken, acceptedFence, sent,
       providerAccepted, effects, keyAlive, unknown, dbEpoch, checkpoint>>

Next ==
  \/ CommitApprovalAndOutbox
  \/ Revoke
  \/ PropagateRevocationEpoch
  \/ ClaimRelay
  \/ Send
  \/ ProviderApply
  \/ LoseResponse
  \/ ExpireKey
  \/ Checkpoint
  \/ RestoreOldSnapshot
  \/ DetectRollback

TypeOK ==
  /\ grant \in {"unused", "consumed"}
  /\ outbox \in BOOLEAN
  /\ revoked \in BOOLEAN
  /\ authEpoch \in 0..1
  /\ approvedEpoch \in 0..1
  /\ providerMinEpoch \in 0..1
  /\ relayToken \in 0..2
  /\ acceptedFence \in 0..2
  /\ sent \in BOOLEAN
  /\ providerAccepted \in BOOLEAN
  /\ effects \in 0..1
  /\ keyAlive \in BOOLEAN
  /\ unknown \in BOOLEAN
  /\ dbEpoch \in 0..1
  /\ checkpoint \in 0..1
  /\ blocked \in BOOLEAN

NoSendWithoutAuthority ==
  sent => (grant = "consumed" /\ outbox)

NoFalseRollbackBlock ==
  blocked => dbEpoch < checkpoint

Spec == Init /\ [][Next]_vars

=============================================================
