# AI Guidance for OpenIntent Schema Development

## Purpose and Audience

This document provides design principles, technical tenets, and a change workflow for evolving the [OpenIntent](https://github.com/google/openintent) Wi-Fi intent schema (`release/2.0.0/models/src/openintent-wifi.yaml` and its generated JSON Schema `oi-wifi.schema.json`).

**Who should read this:**
- **AI coding agents** drafting schema proposals, refactoring definitions, writing examples, or reviewing pull requests.
- **Human contributors** (network operators, wireless engineers, tool authors, and hardware vendors) proposing or reviewing changes to the OpenIntent data model.

OpenIntent exists to make Wi-Fi design and deployment data portable across planning tools, automation pipelines, and vendor management systems. Every schema change should move the standard closer to practical, low-friction interoperability.

---

## Core Design Principles

All schema proposals and reviews must uphold these seven core principles.

### 1. Prioritize Features That Exist in Wi-Fi Design Software Today

**Rationale:** OpenIntent succeeds when real planning tools (such as Ekahau AI Pro, Hamina Wireless, and AirMagnet) and enterprise management platforms (such as Juniper Mist, Cisco Catalyst Center / Meraki, and HPE Aruba Central) can export and import it without inventing unsupported concepts. Modeling speculative or theoretical features bloats the schema and slows adoption.

**Practical guidance:**
- Ground every new object or property in capabilities that exist across multiple shipping tools today—for example, floorplan scaling, wall attenuation materials, coverage/exclusion areas, holes in floors, planned AP placement and orientation, radio/antenna settings, switch/closet (IDF/MDF) mapping, multi-floor building alignment, and site survey paths.
- Before adding a field, verify at least two real tools or workflows produce or consume that data.
- Defer emerging or niche concepts until tooling converges on how they are represented.

### 2. Do Not Lock Into Vendor-Specific Implementations

**Rationale:** OpenIntent is a vendor-neutral interoperability standard. Embedding one vendor's abstractions, workflows, or naming conventions breaks portability and discourages competing vendors from implementing the schema.

**Practical guidance:**
- Model declarative physical and RF facts (e.g., `manufacturer`, `model`, `channel`, `channel_width`, `transmit_power`, `radio_function`) rather than vendor-specific policy constructs (such as Cisco RF profiles, Mist templates, or Aruba AP groups).
- Use internationally neutral structures—for example, `building_address` uses `address_lines`, `locality`, `administrative_area`, and `postal_code` rather than US-specific `street`/`state`/`zip`.
- Do not add vendor-only identifiers or proprietary metadata to the core schema. Direct implementers to [Vendor Schema Guidelines](vendor_schema_guidelines.md) to attach vendor-prefixed keys (such as `hamina_planner_id` or `meraki_network_id`).

### 3. Minimize Required Fields

**Rationale:** An OpenIntent payload is used across different stages of the network lifecycle. A predictive design has floorplans, walls, and planned APs (no MAC addresses, serial numbers, or claim codes); a Day-1 staging export may contain only AP inventory and closet assignments; a validation survey export may contain only floorplans and `survey_paths`. Excessive `required` constraints force producers to fabricate placeholder data.

**Practical guidance:**
- Require only the minimum fields needed to identify an object or make it structurally valid (for example, `openintent_version` at the root; `name` on `accesspoint`, `switch`, `closet`, and `building`; `name` and `dimensions` on `floorplan`; `x`, `y`, and `unit` on `coordinate_xyz`).
- Leave lifecycle-specific attributes (`mac_address`, `serial_number`, `claim_code`, `ip_address`, `connected_switch`, `coordinates`, `dot11_radios`) optional.
- Avoid `minItems: 1` on optional arrays unless an empty array is genuinely invalid; exporters commonly emit empty arrays (e.g., `"closets": []`) when a floorplan has none.

### 4. Keep Aspects of the Schema Reusable

**Rationale:** Wi-Fi infrastructure shares many recurring primitives—coordinates, orientations, polygons, materials, RF bands, and connectors. Defining them once in `$defs` reduces duplication, prevents drift between objects, simplifies generated client classes, and makes it easier for future non-Wi-Fi OpenIntent models to adopt the same patterns.

**Practical guidance:**
- Extract shared primitives into `$defs` and reference them with `$ref` (e.g., `#/$defs/coordinate`, `#/$defs/orientation`, `#/$defs/material`, `#/$defs/area`, `#/$defs/frequency_bands`, `#/$defs/rf_connector`).
- Reuse existing definitions before creating new ones: `coordinate` serves `accesspoint`, `switch`, `closet`, `antenna`, `reference_marker`, `area`, and `path_point`; `area` serves `attenuation_area`, `coverage_area`, and `hole_in_floor`.
- Avoid copy-pasting inline validation rules (such as hex color regexes or unit enums) across multiple objects—extract a shared definition when a pattern is used more than once.

### 5. Make Implementation Easy

**Rationale:** Implementers consume OpenIntent using a wide range of languages, JSON Schema validators, and code generators (such as `python-jsonschema-objects`, Pydantic, Go structs, and TypeScript interfaces). Complex schema mechanics create brittle parsers and uneven support across libraries.

**Practical guidance:**
- Prefer flat, explicit, predictable structures over advanced JSON Schema composition (`if`/`then`/`else`, `dependentSchemas`, `patternProperties`, `$dynamicRef`, or deeply nested `oneOf`/`anyOf` unions).
- Use explicit discriminator fields when consumer logic differs—for example, `survey_path.path_type` (`POINT` vs. `CONTINUOUS`) tells parsers how to interpret `path_points` without inferring it from timestamps or geometry.
- Keep property types unambiguous; avoid polymorphic multi-type declarations like `type: ["string", "integer"]`.
- Use consistent `snake_case` keys and straightforward JSON types so generated bindings are clean and idiomatic.

### 6. Avoid Requiring Excessive Calculations

**Rationale:** Different tools work in different native units and coordinate spaces (pixels on a raster image, meters or feet on CAD plans, WGS84 latitude/longitude for GPS/outdoor maps). Requiring every consumer to implement unit conversion, coordinate projection, or RF link-budget math introduces rounding bugs and duplicated effort.

**Practical guidance:**
- Allow producers to supply pre-computed representations in multiple unit systems. For example, `coordinates` and `dimensions` are arrays so an exporter can include `pixels`, `meters`, `feet`, and `coordinate_lat_long` side by side—consumers pick the entry matching their native system.
- Support both raw and derived RF fields when tools commonly expose either—for example, `dot11_radio` provides both `transmit_power` (conducted, per-chain) and `transmit_eirp`, and `rf_properties` supports both `attenuation_flat` and `attenuation_per_m`.
- Never require consumers to invent or back-calculate missing physical values (as `material.thickness_m` notes: omit thickness and use flat attenuation rather than faking thickness with arbitrary formulas).
- Where geometry or transforms are unavoidable (such as `floor_transform`), document the exact coordinate origin (lower-left corner) and order of operations (scale, then rotation, then translation) so every implementation computes the same result.

### 7. Keep the Schema Easy to Read by Humans

**Rationale:** The schema is the primary specification read by wireless engineers, tool developers, and reviewers—not just machines. A clear, self-documenting schema prevents misinterpretation and lowers the barrier to community contributions.

**Practical guidance:**
- Author and review changes in YAML (`src/openintent-wifi.yaml`), then generate the JSON file (`oi-wifi.schema.json`) from it.
- Write clear, concise `description` text on every definition and property. Explicitly state units (`dBm`, `dBi`, `meters`, `watts`, `degrees`, Unix epoch seconds), sign conventions (e.g., `orientation` yaw/pitch/roll described like a plane in flight), and default semantics when omitted (e.g., `hole_in_floor.inverted` defaults to `false`).
- Choose descriptive names and self-explanatory enums (`CLIENT_ACCESS`, `FREQ_6GHZ`, `20_MHz`) over terse or ambiguous abbreviations.
- Include concrete `examples` on non-obvious fields (timestamps, URIs, identifiers, hex colors) so expected values are immediately clear.

---

## Proposed Additional Tenets

Based on JSON Schema Draft 2020-12 best practices and real-world interoperability lessons, the project should adopt these additional tenets:

### 1. Versioning and Backward Compatibility
**Rationale:** Downstream parsers and exporters upgrade on different schedules; unannounced breaking changes fracture the ecosystem.
- Follow Semantic Versioning for `openintent_version` and schema releases.
- Favor backward-compatible, additive changes (new optional properties, new optional `$defs`) in minor releases.
- Never silently remove or rename a property; mark it `"deprecated": true` with migration guidance in its `description` before removing it in a major release.
- Treat tightening `required`, narrowing `enum` values, restricting `pattern`/ranges, or changing a property's `type` as breaking (major-version) changes.

### 2. Open Extensibility by Default (No `additionalProperties: false`)
**Rationale:** OpenIntent explicitly permits vendor-prefixed extension fields in payloads to avoid blocking vendor-specific workflows (see [Vendor Schema Guidelines](vendor_schema_guidelines.md)).
- Do **not** add `additionalProperties: false` to OpenIntent object schemas; doing so rejects valid vendor-prefixed keys such as `meraki_*` or `hamina_planner_*`.
- Reserve unprefixed property names for the OpenIntent standard, and avoid introducing core field names that mimic common vendor prefixes.

### 3. Strict JSON Schema Draft 2020-12 Compliance
**Rationale:** Mixing keywords from older JSON Schema drafts (Draft-04/07) or OpenAPI causes silent validation failures or broken code generation across validators.
- Use valid Draft 2020-12 keywords only:
  - Use numeric `exclusiveMinimum: 0` (not Draft-04 boolean `exclusiveMinimum: true` paired with `minimum: 0`).
  - Use `examples` as an array (e.g., `examples: ["WLANPI-Go"]`), not the OpenAPI singular `example`.
  - Keep `$defs` as the sole container for local definitions (not legacy `definitions`).
- Remember that Draft 2020-12 treats `format` (e.g., `uri`, `ipv4`) as an annotation by default unless a validator enables format assertion. Where strict syntactic validation matters (such as `mac_address` or `display_color`), pair clear descriptions with an explicit `pattern`.

### 4. Consistent Naming, Units, and Formatting Conventions
**Rationale:** Predictable naming and standard formats reduce cognitive load and prevent subtle bugs when mapping between tools.
- Use `snake_case` for all property names and `$defs` keys; use `UPPER_SNAKE_CASE` for categorical enums (except unit strings like `meters`, `feet`, `pixels` and channel widths like `20_MHz`).
- Make units unmistakable: either pair a numeric value with a `unit` enum (like `offset_value` or `dimension`) or include the unit in the field name/description (like `thickness_m` or `poe_budget` in watts).
- Standardize external formats wherever an established standard exists: lowercase colon-delimited MAC addresses, ISO 3166-1 alpha-2 country codes, ISO 6709 decimal degrees for latitude/longitude, RFC 3986 URIs, `#RRGGBB` hex colors, and Unix epoch timestamps.

### 5. Separate Deployment Intent from Operational State
**Rationale:** Mixing live controller telemetry (active client counts, current channel utilization, interface counters, uptime) into a declarative deployment schema blurs ownership and creates bloated, rapidly stale payloads.
- Keep `oi-wifi` focused on desired deployment intent, physical environment modeling, and survey inputs used to plan or validate a design.
- If operational state or assurance reporting is ever needed, model it as a separate schema rather than interleaving telemetry fields into intent objects.

### 6. Security and Privacy by Design
**Rationale:** Wi-Fi intent payloads contain sensitive physical and network topology details (floorplans, IDF/MDF closet locations, switch management IPs, serial numbers, claim codes, MAC addresses) and are frequently shared across integrators, contractors, and vendors.
- Never add credential or secret fields (WPA/PSK passphrases, RADIUS shared secrets, SNMP community strings, API tokens) to the schema.
- Keep sensitive hardware and network identifiers (`claim_code`, `serial_number`, `mac_address`, `ip_address`) optional so payloads can be redacted or shared safely in pre-deployment phases.
- Note in descriptions when URIs (such as `map_uri` or `path_data_uri`) may reference local or access-controlled resources that not all consumers can resolve.

### 7. Testability and Fixture-Backed Changes
**Rationale:** Subtle defects—such as a misspelled `$ref` target (`#/$defs/coordinates` vs. `#/$defs/coordinate`), invalid regexes, or YAML-to-JSON drift—are easy to miss in manual review.
- Every schema change must validate cleanly against the JSON Schema Draft 2020-12 metaschema with all `$ref` pointers resolved.
- Maintain representative valid (and, where helpful, intentionally invalid) JSON example payloads under `release/<version>/models/examples/` that exercise new and modified definitions.
- Verify that the generated `oi-wifi.schema.json` matches `src/openintent-wifi.yaml` and loads cleanly in standard validators and object builders (such as `jsonschema` and `python-jsonschema-objects`).

---

## Applying This Guidance

Follow this workflow when proposing or reviewing a schema change:

1. **Confirm real-world need:** Identify which Wi-Fi design tools, NMS platforms, or deployment workflows produce or consume the proposed data, and check whether an existing `$defs` component already covers it.
2. **Check vendor neutrality and minimal requirements:** Ensure the proposal avoids vendor-specific semantics, keeps new fields optional unless strictly necessary for identity/validity, and leaves objects open for vendor-prefixed extensions.
3. **Edit the YAML source:** Make changes in `release/<version>/models/src/openintent-wifi.yaml` (never hand-edit the generated JSON directly). Write clear `description` fields with units, coordinate conventions, and Draft 2020-12 `examples`.
4. **Regenerate the JSON Schema:** Convert YAML to JSON as documented in [Contributing](contributing.md):
   ```bash
   yq eval openintent-wifi.yaml -ojson -P > ../oi-wifi.schema.json
   ```
5. **Validate and test:**
   - Validate `oi-wifi.schema.json` against the JSON Schema Draft 2020-12 metaschema and confirm all `$ref` targets exist.
   - Update or add example payloads under `release/<version>/models/examples/` and validate them against `oi-wifi.schema.json`.
   - Test deserialization with a consumer library (e.g., `python-jsonschema-objects` as shown in [Example Implementations](Example_Implementations.md)) to confirm the change is easy to implement.
6. **Submit for community review:** Open a pull request summarizing the use case, which tools/workflows it supports, any compatibility impact, and how it was validated. For larger design questions, bring the proposal to the OpenIntent mailing list or community meeting.
