# Test Strands over MCP and A2A · 2.3.0rc1

Install Studio and the strands extra using [the checkout instructions](../../../INSTALL.md). Run the command from the repository root in a separate process. The [offline runner](../../../scripts/run_example.py) deliberately refuses to open sockets.

```bash
python -c "from examples.patterns.strands_protocol_graph.example import run; print(run())"
```

The [example](example.py) starts temporary servers on 127.0.0.1, exchanges an echo through each protocol and stops them. It uses a fixture model and a zero-request budget. Look for two rows, one for each transport, and zero inference requests. This only checks local protocol behavior.

[Strands notebook](../../../tutorials/frameworks/03_strands.ipynb) · [Actor comparison](../../framework_interop/README.md)
