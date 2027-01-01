# Typed project relationships

## Purpose

Connect file and behavior identities to their declared and observed relationships.

## Requirements

### Requirement: Each tracked path and typed fact has one address

Lockstep SHALL preserve version-one links for existing readers and provide a generated map keyed by repository, kind and local identity. Include every tracked path, even when its purpose is unknown. Keep directories, plans, code, decisions, requirements and scenarios distinct. Derive directional links from declarations and observed references, with reverse navigation from the same data. Store stable structural information separately from current test outcomes.

Source: Brian, 2026-12-31: "ok i approve all your recommendations. go ahead and implement this in my github repos in the order you think is best" (AES system map, typed links and local ownership).

#### Scenario: A shared name keeps both facts

- **GIVEN** a requirement and scenario with the same local ID, a linked test and an unrelated tracked file
- **WHEN** the map is built
- **THEN** the requirement leads to the distinct example and its test, and the unrelated file has its own address
