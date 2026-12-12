# SubQ Savant whole-repo demo run — 12 Dec 2026

- Repo: OpenZeppelin/openzeppelin-contracts @ 333eff14b3ba9b93717f9f1a2c177d7235f660f6 (public, audited)
- Input: 26 Solidity files (contracts/, mocks excluded), 179,999 chars concatenated into ONE request (streaming)
- Model: subq-savant-1.4, max_tokens 16384
- HTTP: 200; latency: 411.1s
- Usage: prompt_tokens 43499, completion_tokens 22895 (reasoning 17677), total 66394; response 20,589 chars
- Earlier attempts same day (honest log): 177 files/999,883 chars (244,194 prompt tokens) accepted, reasoning consumed full 8192 max_tokens, empty answer; 100 files/499,728 chars (121,087 prompt tokens) same at 16384; two non-streaming retries dropped by gateway. Streaming fixed the connection drops.

## Savant response (excerpt, first ~6k of 20,589 chars)

## Scope note

The concatenation I received is shorter than stated (it ends mid-way through `contracts/interfaces/IERC20.sol`), and several files the code depends on are only referenced, not included: `Context`, `ERC165`, `EnumerableSet`, `Math`, `SafeCast`, `Time`, `Multicall`, `TransientSlot`, `Address`, `Hashes`, `LowLevelCall`, `Bytes`, `Calldata`, `Packing`, `ERC4337Utils`, `draft-ERC7579Utils`, `AbstractSigner`, `SafeERC20`, `IERC4337`, `IERC7786`. Claims that depend on those (e.g. `Time.Delay` slot packing, `ERC7579Utils.execBatch` decoding) are explicitly out of scope below. Everything I assert is grounded in the text that was provided.

---

## 1. Architecture map

**`access/` – classic role-based access control**
- `AccessControl` is the base: a `mapping(bytes32 role => RoleData{hasRole, adminRole})`, with `DEFAULT_ADMIN_ROLE = 0` being its own admin. `_grantRole`/`_revokeRole` are the unguarded primitives; `grantRole`/`revokeRole` are gated by `getRoleAdmin(role)`; `renounceRole` is gated by `callerConfirmation == _msgSender()`.
- Two orthogonal decorators hook the same `_grantRole`/`_revokeRole` virtuals: `AccessControlEnumerable` (mirrors membership into `EnumerableSet.AddressSet`) and `AccessControlDefaultAdminRules` (special-cases `DEFAULT_ADMIN_ROLE` with a 2-step, delayed handover plus a separate delayed mechanism for changing the delay itself). Because both override the *same* functions, their behaviour is composition-order dependent.
- `Ownable` → `Ownable2Step` is the single-owner alternative, with `_transferOwnership` as the shared virtual (2-step overrides it to clear `_pendingOwner`).

**`access/manager/` – a central authority**
- `AccessManager` is the policy engine: roles (`uint64`), target configs (`selector => roleId`, per-target `adminDelay`, `closed`), and schedules for delayed operations keyed by `keccak256(caller, target, data)`.
- `AccessManaged` is the client side: the `restricted` modifier asks the authority `canCall(...)` (through `AuthorityUtils.canCallWithDelay`, an assembly `staticcall` that tolerates short/oversized return data). If the caller is not immediate but has a delay, it flips `_consumingSchedule` and calls back `AccessManager.consumeScheduledOp`, which in turn calls back `IAccessManaged(target).isConsumingScheduledOp()` to verify that callback only happens inside a restricted call. This target↔manager round-trip is the core coupling of the module.
- `AccessManager` also administers other contracts: `updateAuthority` calls `target.setAuthority(...)`, and `execute` calls arbitrary targets with the manager as `msg.sender`, using a transient execution-id slot to prove the call was already authorized.
- `IAuthority` is the minimal Dappsys-compatible interface; `IAccessManager` extends the return data with a `uint32 delay` while staying ABI-compatible with it.

**`account/` – ERC-4337 accounts and paymasters**
- `Account` gates on a hardcoded `ENTRYPOINT_V09`, validates a userOp by delegating to `AbstractSigner._rawSignatureValidation`, and pays the EntryPoint prefund.
- `AccountERC7579` replaces signature validation with *validator modules* (selected by the top 20 bytes of the nonce key for userOps, and by the first 20 bytes of the signature for ERC-1271), and adds module install/uninstall + execution. `AccountERC7579Hooked` adds a single hook module wrapped around install/uninstall/execute/fallback. `ERC7821` is an independent minimal batch executor with its own `_erc7821AuthorizedExecutor` hook.
- Paymasters: `Paymaster` (EntryPoint gating + stake/deposit helpers) → `PaymasterERC20` (pre-charge/refund in ERC-20, with penalty accounting) → `PaymasterERC20Guarantor` (third party prefunds, user repays in postOp); `PaymasterERC721Owner` is a separate NFT-holder-based sponsorship policy. `EIP7702Utils` is a small helper for 7702 delegates.

**`crosschain/`** – `ERC7786Recipient` is a stateless receiver whose only security boundary is the abstract `_isAuthorizedGateway`.

**`interfaces/`** – re-export aliases only.

Cross-module interaction in practice: an `AccessManager` can be the `authority` of an `AccessManaged` account, or the owner/admin of an `AccessControl`/`Ownable` contract; a `Paymaster` and an `Account` are both registered with the same EntryPoint. These modules do not import each other – they meet only through those external interfaces.

---

## 2. Cross-contract trust assumptions and invariants a chunked review would miss

1. **`AccessManaged` ↔ `AccessManager` handshake.** `AccessManaged._checkCanCall` is only allowed to consume a schedule because `AccessManager.consumeScheduledOp` re-enters the target and requires `isConsumingScheduledOp() == selector`, a flag that is only true during that exact call. Reviewed separately, either half looks like a plain external call; together they form a reentrancy-shaped (target → manager → target) but self-limiting loop. The manager-side callback is a `staticcall` because the interface function is `view`.
2. **The transient execution id.** `AccessManager.execute` stores `hash(target, selector)` in transient storage and `canCall`/`_canCallSelf` return "allowed" only when `caller == address(this)` *and* the id matches. The invariant is that any call arriving at the manager with `msg.sender == manager` was authorized by an outer `execute`. It is preserved across nesting by save/restore (`executionIdBefore`), and it is selector-scoped, so a target that re-enters the manager cannot borrow a different function's authorization.
3. **`setAuthority` is a reserved selector on every target**, not just `AccessManaged` ones (`AccessManager.canCall`, `_setTargetFunctionRole` rejects configuring it, `_getAdminRestrictions` special-cases it via `updateAuthority`). A target with an unrelated function whose selector collides with `setAuthority(address)` inherits ADMIN_ROLE + target admin delay. This is documented in `IAccessManager` as intentional.
4. **Delegatecall-into-self defeats selector-scoped policy.** Both 

_[excerpt ends]_
