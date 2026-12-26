# Authoring Skill interoperability · 2.3.0rc1

The canonical Systems package is `../../skills/agentic-systems`: it retains all
15 previous resources, adds the 2.3 package reference and uses the authorized
1023×1023 PNG (377932 bytes). The SDK wheel bundles that Systems package.

`agentic-wallet/` is a separate four-file authoring companion copied from the
reviewed personal Skill, with its losslessly optimized 1254×1254 PNG (435542
bytes). Its original instructions target Wallet 1.4.0rc1/Systems 2.1.9; they are
interoperability input, not newly certified 2.3 authoring guidance. No scripts
from the package are executed. It is neither bundled in the Systems wheel nor
installed as the Wallet Python SDK. Wallet 1.5.0 requires Systems <=2.2.0.

Both can be read and bound through the same `toolkit.SkillPackage` API, then
exported as separate ZIPs. Caller-defined synthetic Tools prove the package
binding and deterministic Graph/System contract, not Wallet business behavior
or semantic execution of instructions by an LLM. The consolidated distribution
contains the Systems wheel/sdist, Systems ZIP and separate Wallet ZIP.

Provenance: isolated copies of the user-authorized installed Skills; no originals
are overwritten. Image evidence and exact original manifests are preserved in
`evidence/skills-230/interop13-png-resized`. Systems PNG SHA256:
`6a1bab4c1d8a4ebc277229c977898754c513270cbe285560b0287713874b024e`.
Wallet PNG SHA256:
`b34abda0bfcb2c9f4596659ac59e2008d2801c6041d7c2a58281d3834b07859a`.
