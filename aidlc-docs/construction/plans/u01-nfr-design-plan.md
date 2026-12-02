# U01 NFR Design plan

- [x] Reload approved Functional Design and NFR Requirements (option B).
- [x] Resolve the five pattern questions below from the decisions already recorded.
- [x] Define recovery, isolation, performance, privacy and local component boundaries.
- [x] The team approved the patterns and logical components at `7a3b89e`.

### Recovery: what can replace an unavailable source?
[Answer]: Use an identified compatible snapshot or offer explicitly labeled demo mode. A failed change preserves the last verified plan. Basis: approved FR-09/10 and U01 functional model.

### Scale: how much concurrency must the design support?
[Answer]: One student per local application with isolated sessions. Guard concurrent clicks, outdated results and repeated changes by revision and pending ID. Basis: approved NFR requirements and Inception planning service.

### Performance: how long may work continue?
[Answer]: B, previously confirmed. The limits are 2 seconds per warm local preview, 8 seconds per warm fixture recommendation and 30 seconds per external operation including bounded retries.

### Security: where are private data and credentials allowed?
[Answer]: PDF and extracted text remain local and transient. Only verified course IDs reach the planning service. Only required non-sensitive fields may reach a configured inference provider. Keys come from the local environment. Basis: NFR-02 and functional data boundaries.

### Logical components: which process owns a schedule and which data survive restart?
[Answer]: One loopback planning service owns a revisioned in-memory session and its immutable snapshot. SQLite holds permitted catalog cache and opt-in preferences. The UI owns selection and unconfirmed text. Basis: approved U01 contracts.

These answers reuse recorded decisions. Detailed pattern choices are submitted below for review.
