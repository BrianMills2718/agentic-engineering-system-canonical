# Tasks

- [ ] Tests first, one per new scenario, each seen failing before the code changes
- [ ] `ship_regen`: restore the tree after a failed or refused regeneration
- [ ] `ship_regen`: refuse writes outside generated text, naming the files
- [ ] `ship`: drop the `SHIP_REGENERATE` environment override; tests set the module's command
- [ ] Log line names the commit
- [ ] Positive control: the real `lockstep check project` output passes the boundary check
