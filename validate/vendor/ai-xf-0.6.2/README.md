# AI-XF 0.6.2 reference validator

`ai-xf-validate.py` is copied unchanged from [`tools/ai-xf-validate.py`](https://github.com/DavidROliverBA/ai-xf-format/blob/2a283a0c1309b71cb22dba00cfc4abbc04e5fbfc/tools/ai-xf-validate.py) at tag `v0.6.2` (commit `2a283a0`), under its [MIT licence](LICENSE).

It implements the [AI-XF 0.6.2 specification](https://github.com/DavidROliverBA/ai-xf-format/blob/v0.6.2/SPEC.md), a superset of [OKF 0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/527e81aff55992be21507e97004286789126f88c/SPEC.md).

It skips files that are symbolic links leading out of the bundle (OKF 0.3 §3.2), so `okf_validate.py` gives it a copy of the bundle, not links to it.

Don't edit it: to support a new AI-XF version, copy that version's validator into a new `ai-xf-<version>/` folder next to this one.
