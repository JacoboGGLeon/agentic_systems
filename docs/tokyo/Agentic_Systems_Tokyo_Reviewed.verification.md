# Tokyo walkthrough verification

Local Systems 2.2.0 candidate wheel (not a public release). SHA-256: `e7343bad3e2cec1a8bda81a8d54732e93f26a9557d894481f33f1d6cc79f2a42`.

- Installed the wheel in an isolated target; no dependency downloads. Confirmed the integrated Skill implementation.
- Executed all 19 main code cells with provider network blocked; Python exit code 0. The first 18 outputs match the previously executed notebook exactly.
- Individual customer verdicts now validate identity, currency, amount and decision. The aggregate independently checks three offers and the result status. Mutations for amount, currency, decision, duplicate, missing customer and wrong aggregate count passed.
- The three recorded Skill closeout runs passed on the native framework: OpenAI GPT-4.1 mini, Ollama Cloud Gemma 4 31B and local Qwen3 4B; six real requests on the earlier campaign; no new live requests for this review.
- The historical bakery OpenAI figures remain historical; the updated optional model recipe has not been rerun.

- 133 selected source/contract/grammar regression cases passed against the isolated installed wheel, with process exit code 0.
- Chromium at 390 x 844 and 1440 x 1000 verified 10 embedded diagrams and the 12-row grammar table with no page or table overflow. No remote requests during rendering.
