# Give me media docena, please?

## Systems → Saturday in London

November is almost here. After eleven months away from Mexico, Marisol gets
a photo of the bread her family bought for the ofrenda. “Where’s mine?”
Her brother sends a pin. A Mexican bakery just opened two stops away.

Tomás runs the bakery. He wants people to find the right bread even if
they cannot find the words for it in English.

> One of those with the little bones on top, like the ones my grandmother
> bought for the ofrenda. And give me media docena of something sweet, please.

The screen can hear about a tray but cannot see a pointing hand. The
description suggests traditional pan de muerto. Ask whether she wants
the unfilled one with orange blossom. Confirm the assortment before pricing.

> ¡Ese mero! One of my flatmates doesn't eat chocolate. Surprise me with
> the rest. I've got 300 Mexican pesos left on my card.

Six servings matter more than their size. Offer a mix of three vanilla
and three chocolate minis alongside the traditional loaf. Marisol sees
the revised total and agrees. Seven pieces go into one bag. Nobody
has to give up breakfast.

## Wallet ← The following Saturday

Marisol wants the same assortment. Her personal receipt tells her which
sizes and flavours to request. A fresh quote and fresh consent are required.

Tomás wants to understand why the smaller pastries worked. He follows
the two offers back to the request for six servings, inspects the checks
and asks how much the conversation cost. Only his business view needs
the model usage and tariff. Neither party needs the other's private ledger.

The reader can compare the two receipts by reference, reconcile the card
fee and inspect both monitors. Reopening a receipt must never place an order.

Marisol returns with her flatmates. Tomás has added a line to the menu
explaining the little bones of dough. This time she takes a picture
for her brother. “Where’s mine?” he writes back.

## Fixture contract

The demonstration uses fictitious prices and simulates preparation. It
does not charge cards, move stock in a real store or operate a locker.
The conversation above is a script. B04 starts after clarification.

| SKU | GBP pence | Initial units |
|---|---:|---:|
| traditional | 300 | 20 |
| filled | 450 | 10 |
| chocolate | 150 | 30 |
| vanilla | 150 | 30 |
| mini_chocolate | 125 | 24 |
| mini_vanilla | 125 | 24 |

Order LON-0211 requests one traditional loaf and six pastries with at
least one vanilla. The regular and mini proposals both split flavours 3/3.
The test rate is 24 MXN per GBP. Multiply pence by 24 for MXN centavos.
Round the 500 basis point fee half up once on the basket. Use integer
minor units. A missing rate blocks a quote. The budget is 30000 centavos.

| Offer | Pence | Base | Fee | Total | Remaining | Decision |
|---|---:|---:|---:|---:|---:|---|
| Regular | 1200 | 28800 | 1440 | 30240 | -240 | over_budget |
| Mini | 1050 | 25200 | 1260 | 26460 | 3540 | ask |

The confirmed offer must match the folio, items, total, fee and currency
terms exactly. Declining, changing a price or exhausting stock prevents
preparation. Stock changes belong to the later Environment. The offline
example computes a decision only. No purchase side effects are performed.
