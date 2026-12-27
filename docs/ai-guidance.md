# AI Guidance for OpenIntent Schema Development

> **Status:** Draft (pending maintainer adoption). Normative keywords (`MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT`, `MAY`) follow [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).

## Purpose and Audience

This document provides design principles, technical tenets, AI-specific rules, known schema deviations, and a change workflow for evolving the [OpenIntent](https://github.com/google/openintent) Wi-Fi intent schema (`release/2.0.0/models/src/openintent-wifi.yaml` and its generated JSON Schema `oi-wifi.schema.json`).

**Who should read this:**
- **AI coding agents** drafting schema proposals, refactoring definitions, writing examples, or reviewing pull requests.
- **Human contributors** (network operators, wireless engineers, tool authors, and hardware vendors) proposing or reviewing changes to the OpenIntent data model.

OpenIntent exists to make Wi-Fi design and deployment data portable across planning tools, automation pipelines, and vendor management systems. Every schema change SHOULD move the standard closer to practical, low-friction interoperability.

---

## Core Design Principles

All schema proposals and reviews MUST uphold these seven core principles.

### 1. Prioritize Features That Exist in Wi-Fi Design Software Today

**Rationale:** OpenIntent succeeds when real planning tools (such as Ekahau AI Pro, Hamina Network Planner, and NetAlly AirMagnet Survey PRO) and enterprise management platforms (such as Juniper Mist, Cisco Catalyst Center / Meraki, and HPE Aruba Central) can export and import it without inventing unsupported concepts. Modeling speculative or theoretical features bloats the schema and slows adoption.

**Practical guidance:**
- Ground every new object or property in capabilities that exist across shipping tools today—for example, floorplan scaling, wall attenuation materials, coverage/exclusion areas, holes in floors, planned AP placement and orientation, radio/antenna settings, switch/closet (IDF/MDF) mapping, multi-floor building alignment, and site survey paths.
- New fields SHOULD be supported by more than one tool or documented workflow; maintainers decide exceptions.
- Defer emerging or niche concepts until tooling converges on how they are represented.

### 2. Do Not Lock Into Vendor-Specific Implementations

**Rationale:** OpenIntent is a vendor-neutral interoperability standard. Embedding one vendor's abstractions, workflows, or naming conventions breaks portability and discourages competing vendors from implementing the schema. At the same time, OpenIntent explicitly permits vendor-prefixed extension fields in payloads so vendors are not blocked on product-specific metadata.

**Practical guidance:**
- Model declarative physical and RF facts (e.g., `manufacturer` on APs and switches, `model`, `channel`, `channel_width`, `transmit_power`, `radio_function`) rather than vendor-specific policy constructs (such as Cisco RF profiles, Mist templates, or Aruba AP groups).
- Use internationally neutral structures—for example, `building_address` uses `address_lines`, `locality`, `administrative_area`, and `postal_code` rather than US-specific `street`/`state`/`zip`.
- MUST NOT add vendor-only identifiers or proprietary metadata to the core schema. Direct implementers to [Vendor Schema Guidelines](vendor_schema_guidelines.md) to attach vendor-prefixed keys (such as `hamina_planner_id` or `meraki_network_id`).
- MUST NOT add `additionalProperties: false` to OpenIntent object schemas; doing so rejects valid vendor-prefixed extension keys. Reserve unprefixed property names for the OpenIntent standard and avoid introducing core field names that mimic common vendor prefixes.

### 3. Minimize Required Fields and Keep Data Requirements Flexible

**Rationale:** An OpenIntent payload is used across different stages of the network lifecycle. A predictive design has floorplans, walls, and planned APs (no MAC addresses, serial numbers, or claim codes); a Day-1 staging export may contain only AP inventory and closet assignments; a validation survey export may contain only floorplans and `survey_paths`. Excessive `required` constraints force producers to fabricate placeholder data.

**Practical guidance:**
- Require only the minimum fields needed to identify an object or make it structurally valid—for example (not exhaustive): `openintent_version` at the root; `name` on `accesspoint`, `switch`, `closet`, and `building`; `name` and `dimensions` on `floorplan`; `x`, `y`, and `unit` on `coordinate_xyz`; `id` and `radio_function` on `dot11_radio`; `wall_type`, `start_point`, and `end_point` on `wall_segment`.
- Accept partial objects and alternative representations of the same fact (see Principle 6).
- Leave lifecycle-specific attributes (`mac_address`, `serial_number`, `claim_code`, `ip_address`, `connected_switch`, `coordinates`, `dot11_radios`) optional.
- SHOULD NOT add `minItems: 1` on optional arrays unless an empty array is genuinely invalid; producers may legitimately emit empty arrays (e.g., `"closets": []`) when a floorplan has none.
- Note for maintainers: `antenna` currently requires `vendor` and `model`, which arguably conflicts with predictive designs using generic antennas (see [Known Deviations](#known-deviations-in-the-current-schema-release200)).

### 4. Keep Aspects of the Schema Reusable

**Rationale:** Wi-Fi infrastructure shares many recurring primitives—coordinates, orientations, polygons, materials, RF bands, and connectors. Defining them once in `$defs` reduces duplication, prevents drift between objects, simplifies generated client classes, and makes it easier for future non-Wi-Fi OpenIntent models to adopt the same patterns.

**Practical guidance:**
- Extract shared primitives into `$defs` and reference them with `$ref` (e.g., `#/$defs/coordinate`, `#/$defs/orientation`, `#/$defs/material`, `#/$defs/area`, `#/$defs/frequency_bands`, `#/$defs/rf_connector`).
- Reuse existing definitions before creating new ones: `coordinate` serves `accesspoint`, `switch`, `closet`, `antenna`, `reference_marker`, `area`, and `path_point`; `area` serves `attenuation_area`, `coverage_area`, and `hole_in_floor`.
- SHOULD NOT copy-paste inline validation rules (such as hex color regexes or unit enums) across multiple objects—extract a shared definition when a pattern is used more than once.

### 5. Make Implementation Easy

**Rationale:** Implementers consume OpenIntent using a wide range of languages, JSON Schema validators, and code generators (such as `python-jsonschema-objects`, Pydantic, Go structs, and TypeScript interfaces). Complex schema mechanics create brittle parsers and uneven support across libraries.

**Practical guidance:**
- Prefer flat, explicit, predictable structures over advanced JSON Schema composition (`if`/`then`/`else`, `dependentSchemas`, `patternProperties`, `$dynamicRef`, or deeply nested `oneOf`/`anyOf` unions).
- Use explicit discriminator fields when consumer logic differs—for example, `survey_path.path_type` (`POINT` vs. `CONTINUOUS`) tells parsers how to interpret `path_points` without inferring it from timestamps or geometry.
- Keep property types unambiguous; MUST NOT use polymorphic multi-type declarations like `type: ["string", "integer"]`.
- Use consistent `snake_case` keys and straightforward JSON types so generated bindings are clean and idiomatic.
- As required by Tenet 5, exercise every new or changed definition in a validated payload under `examples/` so implementers can verify serialization and deserialization against real shapes rather than guessing.

### 6. Avoid Requiring Excessive Calculations

**Rationale:** Different tools work in different native units and coordinate spaces (pixels on a raster image, meters or feet on CAD plans, WGS84 latitude/longitude for GPS/outdoor maps). Requiring every consumer to implement unit conversion, coordinate projection, or RF link-budget math introduces rounding bugs and duplicated effort.

**Practical guidance:**
- Allow producers to supply pre-computed representations in multiple unit systems. For example, `coordinates` and `dimensions` are arrays so an exporter can include `pixels`, `meters`, `feet`, and `coordinate_lat_long` side by side—consumers pick the entry matching their native system.
- Support both raw and derived RF fields when tools commonly expose either—for example, `dot11_radio` provides both `transmit_power` (conducted, per-chain) and `transmit_eirp`, and `rf_properties` supports both `attenuation_flat` and `attenuation_per_m`.
- Never require producers to fabricate, or consumers to back-calculate, physical values (as `material.thickness_m` notes: omit thickness and use flat attenuation rather than faking thickness with arbitrary formulas).
- Use `reference_markers` with both `coordinate_xyz` and `coordinate_lat_long` to let consumers translate coordinate systems without guessing scale.
- Where geometry or transforms are unavoidable (such as `floor_transform`), document the exact coordinate origin (lower-left corner) and order of operations (scale, then rotation, then translation) so every implementation computes the same result.

### 7. Keep the Schema Easy to Read by Humans

**Rationale:** The schema is the primary specification read by wireless engineers, tool developers, and reviewers—not just machines. Clear descriptions, predictable naming, and standard external formats prevent misinterpretation and lower the barrier to community contributions.

**Practical guidance:**
- Author and review changes in YAML (`src/openintent-wifi.yaml`), then generate the JSON file (`oi-wifi.schema.json`) from it.
- Write clear, concise `description` text on every definition and property. Explicitly state units (`dBm`, `dBi`, `meters`, `watts`, `degrees`, Unix epoch seconds) via a paired `unit` enum or in the field name/description, document sign conventions (e.g., `orientation` yaw/pitch/roll described like a plane in flight), and express defaults with the JSON Schema `default` annotation as well as in the description.
- Use descriptive `snake_case` names and self-explanatory enums. New enum values MUST match `^[A-Z0-9_]+$` except where an established external notation is clearer (e.g., `20_MHz`, `80+80_MHz`, or unit strings like `meters`, `feet`, `pixels`).
- Standardize external formats wherever an established standard exists: lowercase colon-delimited MAC addresses, ISO 3166-1 alpha-2 country codes, ISO 6709 decimal degrees for latitude/longitude, RFC 3986 URIs, `#RRGGBB` hex colors, and Unix epoch timestamps.
- As required by Tenet 5, include realistic payloads in `release/<version>/models/examples/` for every new or changed definition; authors SHOULD also add inline Draft 2020-12 `examples` arrays on non-obvious fields (timestamps, URIs, identifiers, hex colors) as supplementary documentation for human readers.

---

## Proposed Additional Tenets

Based on JSON Schema Draft 2020-12 best practices and real-world interoperability lessons, the project SHOULD adopt these additional tenets (to be titled "Additional Tenets" once accepted by maintainers):

### 1. Versioning and Backward Compatibility
**Rationale:** Downstream parsers and exporters upgrade on different schedules; unannounced breaking changes fracture the ecosystem.
- **Release layout and SemVer policy:** `release/<MAJOR>.0.0/` holds every `MINOR` and `PATCH` of that major version. Additive optional fields and new optional `$defs` MUST bump `MINOR`; editorial or description-only fixes MUST bump `PATCH`. Breaking changes (removing or renaming a property, tightening `required`, narrowing `enum` values, restricting `pattern`/ranges, or changing a property's `type`) MUST bump `MAJOR` and open a new `release/<MAJOR>.0.0/` directory.
- **Historical exception:** `2.0.1` and `2.0.2` used patch numbers while adding features (such as the `building` construct in commit `607db7e`), edited in place under `release/2.0.0/`. New releases SHOULD follow the policy above.
- MUST NOT silently remove or rename a property; mark it `"deprecated": true` with migration guidance in its `description` before removing it in a major release.
- Note: `openintent_version` is currently an unconstrained string (tightening it with `pattern: "^\\d+\\.\\d+\\.\\d+$"` would be a breaking change for a major release or an annotation-only convention).

### 2. Strict JSON Schema Draft 2020-12 Compliance
**Rationale:** Mixing keywords from older JSON Schema drafts (Draft-04/07) or OpenAPI causes silent validation failures or broken code generation across validators.
- Target JSON Schema Draft 2020-12 as the current published specification and use valid Draft 2020-12 keywords only:
  - Use numeric `exclusiveMinimum: 0` (MUST NOT use Draft-04 boolean `exclusiveMinimum: true` paired with `minimum: 0`).
  - Use `examples` as an array (e.g., `examples: ["WLANPI-Go"]`), MUST NOT use OpenAPI singular `example`.
  - Keep `$defs` as the sole container for local definitions (MUST NOT use legacy `definitions`).
- SHOULD use an absolute `$id` URI per release (e.g., `https://openintent.example/...` or the canonical repo URI); a relative `$id` resolves against the retrieval URI and makes cross-file `$ref` fragile.
- **Forward compatibility:** MUST NOT use `$dynamicRef` or `$dynamicAnchor`. The in-progress IETF draft (`draft-ietf-jsonschema-json-schema`, expected to become the next revision) makes the dynamic referencing system disjoint from `$ref`/`$id`/`$anchor`, so avoiding it keeps future draft adoption cheap.
- Remember that Draft 2020-12 treats `format` (e.g., `uri`, `ipv4`) as an annotation by default unless a validator enables format assertion. Where strict syntactic validation matters (such as `mac_address` or `display_color`), pair clear descriptions with an explicit `pattern`.

### 3. Separate Deployment Intent from Operational State
**Rationale:** Mixing live controller telemetry (active client counts, current channel utilization, interface counters, uptime) into a declarative deployment schema blurs ownership and creates bloated, rapidly stale payloads.
- Keep `oi-wifi` focused on desired deployment intent, physical environment modeling, and survey inputs used to plan or validate a design.
- If operational state or assurance reporting is ever needed, model it as a separate schema rather than interleaving telemetry fields into intent objects.

### 4. Security and Privacy by Design
**Rationale:** Wi-Fi intent payloads contain sensitive physical and network topology details (floorplans, IDF/MDF closet locations, switch management IPs, serial numbers, claim codes, MAC addresses) and are frequently shared across integrators, contractors, and vendors.
- MUST NOT add credential or secret fields (WPA/PSK passphrases, RADIUS shared secrets, SNMP community strings, API tokens) to the schema.
- Sensitive identifiers (`claim_code`, `serial_number`, `mac_address`, `ip_address`) MUST remain optional (see Principle 3) so payloads can be redacted or shared safely.
- Note in descriptions when URIs (such as `map_uri` or `path_data_uri`) may reference local or access-controlled resources that not all consumers can resolve.

### 5. Testability and Fixture-Backed Changes
**Rationale:** Real defects slip past manual review—for example, in `release/2.0.0`, `openintent-wifi.yaml` contains a broken `$ref` on `building.coordinates` (`#/$defs/coordinates`, which does not exist) and has drifted from `oi-wifi.schema.json` (which has `building.coordinate -> #/$defs/coordinate` plus hand-edited bounds absent from the YAML). Examples also serve as executable documentation for both human readers (Principle 7) and implementers (Principle 5), but only if they stay schema-compliant.
- Every schema change MUST validate cleanly against the JSON Schema Draft 2020-12 metaschema with all `$ref` pointers resolved.
- Every new or changed schema definition and `$defs` component MUST be exercised by at least one realistic payload under `release/<version>/models/examples/`. The mandate applies at the definition level rather than per field because a realistic payload exercising a definition naturally exercises its fields, whereas per-field coverage is unenforceable. Inline Draft 2020-12 `examples` arrays SHOULD be included on non-obvious fields as supplementary documentation, but they are not validated by CI and MUST NOT be used to satisfy this requirement. Adding or changing a definition without a CI-validated payload under `examples/` is not an acceptable PR.
- Every example under `release/<version>/models/examples/` MUST validate against the published `oi-wifi.schema.json` using the canonical validator `python scripts/validate_schema.py release/<version>/models` (which CI and contributors run identically; see [Applying This Guidance](#applying-this-guidance)).
- Intentionally invalid test fixtures MUST live in `release/<version>/models/examples/invalid/` (separate from valid `examples/*.json`) and MUST be asserted to fail validation as expected in CI.
- Verify that the generated `oi-wifi.schema.json` matches `src/openintent-wifi.yaml` and loads cleanly in standard validators (`jsonschema >= 4.26` or `check-jsonschema`) and object builders.

---

## Rules for AI Agents

AI coding agents contributing to or reviewing OpenIntent schemas MUST follow these rules:

- **Verify tool-support claims:** Any claim that a Wi-Fi tool or platform supports a feature MUST cite public documentation or an export format; otherwise mark it `"unverified – needs maintainer confirmation."`
- **Treat legacy material as read-only history:** Treat `release/1.0.0/` and `docs/model_ideas.md` (marked legacy) as historical reference only; MUST NOT model new work on them.
- **Keep PRs focused:** Keep each pull request to one schema concern.
- **Never hand-edit generated JSON:** MUST NOT hand-edit `oi-wifi.schema.json`. Edit `src/openintent-wifi.yaml` and regenerate with `yq`.
- **Never propose a schema change without a CI-validated example:** Follow Tenet 5—every new or changed definition needs a validated payload under `examples/` (inline `examples` arrays alone do not satisfy this rule).

---

## Known Deviations in the Current Schema (`release/2.0.0`)

> **Rule:** Do not fix these incidentally. Fix each in a dedicated PR. Do not copy them as precedent.

The current `release/2.0.0` schema predates this guidance and contains the following known deviations:

- **Draft 2020-12 metaschema failures:** `floor_transform.scale_x` and `scale_y` (`openintent-wifi.yaml:906,914`) use Draft-04 boolean `exclusiveMinimum: true` paired with `minimum: 0` instead of numeric `exclusiveMinimum: 0`.
- **Singular `example` keyword:** 6 uses of OpenAPI-style singular `example` (`openintent-wifi.yaml:803,833,837,841,848,852`) instead of Draft 2020-12 `examples` arrays.
- **`minItems: 1` on optional arrays:** 6 optional arrays specify `minItems: 1` (root `accesspoints` and `floorplans`, `dot11_radios`, `coordinates` on 3 objects, `wall_segments`, and `building.floors`).
- **Duplicated inline patterns and enums:** The `display_color` hex regex is repeated 4 times; the `pixels`/`meters`/`feet` unit enum is repeated 3 times (plus a `feet`/`meters` variant on `antenna.extention.unit_length`).
- **Broken `$ref` and YAML/JSON drift:** `openintent-wifi.yaml:1019` defines `building.coordinates` referencing `#/$defs/coordinates` (which does not exist), while `oi-wifi.schema.json` defines `building.coordinate` referencing `#/$defs/coordinate`.
- **JSON-only constraints:** `oi-wifi.schema.json` contains hand-edited constraints not present in `openintent-wifi.yaml`: latitude/longitude bounds, orientation `tilt` (±90) and `roll` (±180), and `rotation`/`floor_transform.rotation` minimum `0`.
- **Naming inconsistencies:** Enum values `Type-N` (hyphen) and `FREQ_2.4GHZ` (dot); misspelled `antenna.extention`; `antenna.vendor` instead of `manufacturer` (used on APs and switches); `$defs` key `accesspoint` vs. prose `access_point`.
- **Missing units and prose-only defaults:** `dot11_radio.transmit_power` omits `dBm`; `wall_segment.height` and `wall_segment.bottom_height` omit units; `hole_in_floor.inverted` documents its `false` default only in prose without a `default` annotation.
- **Relative `$id`:** `$id: oi_wifi` is not an absolute URI.
- **Required antenna hardware fields:** `antenna` requires `vendor` and `model`, which may conflict with predictive designs using generic antennas (flagged for maintainer review).

---

## Applying This Guidance

Follow this workflow when proposing or reviewing a schema change:

1. **Confirm real-world need:** Identify which Wi-Fi design tools, NMS platforms, or deployment workflows produce or consume the proposed data (citing docs/exports or marking unverified), and check whether an existing `$defs` component already covers it.
2. **Check vendor neutrality and minimal requirements:** Ensure the proposal avoids vendor-specific semantics, keeps new fields optional unless strictly necessary for identity/validity, and leaves objects open for vendor-prefixed extensions (no `additionalProperties: false`).
3. **Edit the YAML source:** Make changes in `release/<version>/models/src/openintent-wifi.yaml` (MUST NOT hand-edit `oi-wifi.schema.json`). Write clear `description` fields with units, coordinate conventions, `default` annotations where applicable, and Draft 2020-12 `examples` arrays.
4. **Regenerate the JSON Schema and check for drift:** Run from `release/<version>/models/src/` using **mikefarah `yq` v4** (as documented in [Contributing](contributing.md)):
   ```bash
   yq eval openintent-wifi.yaml -ojson -P > ../oi-wifi.schema.json
   ```
   After regenerating, run `git diff` on `oi-wifi.schema.json`; any change you did not make in YAML indicates pre-existing drift. Stop and report it rather than silently dropping constraints.
5. **Validate and test:**
   - Pin `jsonschema >= 4.26` (installed via `scripts/requirements.txt`). Note that the in-progress IETF JSON Schema draft (`draft-ietf-jsonschema-json-schema`) is not yet supported by tooling and MUST NOT be adopted until OpenAPI 3.1 and vendor tools align.
   - From the repository root, install the pinned validator and run the canonical validation script (the exact command CI runs in `.github/workflows/validate.yml`):
     ```bash
     pip install -r scripts/requirements.txt
     python scripts/validate_schema.py release/<version>/models
     ```
     This checks the Draft 2020-12 metaschema and `$ref` resolution on both YAML and JSON, checks that regenerating the JSON from the YAML with step 4's `yq` command yields the committed `oi-wifi.schema.json` as a document (semantic comparison, so it needs mikefarah `yq` v4 on `PATH`), validates all `examples/*.json` payloads, and asserts every `examples/invalid/*.json` fixture fails as expected.
   - *Alternatives/fallbacks* (if running outside the repo scripts, from `release/<version>/models/`):
     ```bash
     python -c "import glob, json, jsonschema as j; s = json.load(open('oi-wifi.schema.json')); j.Draft202012Validator.check_schema(s); v = j.Draft202012Validator(s); [v.validate(json.load(open(f))) for f in glob.glob('examples/*.json')]; [(_ for _ in ()).throw(AssertionError(f'Expected failure: {f}')) for f in glob.glob('examples/invalid/*.json') if not list(v.iter_errors(json.load(open(f))))]"
     ```
     or `check-jsonschema --check-metaschema oi-wifi.schema.json`.
   - Add or update realistic valid payloads under `release/<version>/models/examples/` (and intentionally invalid fixtures under `release/<version>/models/examples/invalid/`) per Tenet 5; PRs without a CI-validated payload under `examples/` are not acceptable.
   - Test deserialization with a consumer library such as `python-jsonschema-objects` (see [Example Implementations](Example_Implementations.md); note its paths and examples predate 2.0—load `release/<version>/models/oi-wifi.schema.json` instead).
6. **Update release metadata and submit for community review:**
   - Update `docs/CHANGELOG` and bump `openintent_version` in example payloads when cutting a release or changing the version.
   - Open a pull request scoped to one schema concern summarizing the use case, supported tools/workflows, compatibility impact, and validation output. For larger design questions, bring the proposal to the OpenIntent mailing list or community meeting.
