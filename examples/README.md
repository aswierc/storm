# Workshop examples

These fictional workshops are ready to explore in Storm. Download the repository or clone it, then open [the gallery](index.html) in a browser. Each board is a standalone HTML file and works offline.

| Workshop | Explore | Model |
| --- | --- | --- |
| Gift box | [Context map](gift-box.html#context) · [Scenario](gift-box.html#process/scenario-S1) | [JSON](gift-box.json) |
| Theater seats | [Context map](theater-seats.html#context) · [Scenario](theater-seats.html#process/scenario-S1) | [JSON](theater-seats.json) |
| Podcast release | [Context map](podcast-release.html#context) · [Scenario](podcast-release.html#process/scenario-S1) | [JSON](podcast-release.json) |
| Shopping cart | [Process Model](shopping-cart.html#process/model) | [JSON](shopping-cart.json) |
| Cart coupon | [Process Level](cart-coupon.html#process) | [JSON](cart-coupon.json) |
| Order fulfillment | [Design Level](order-fulfillment.html#design) | [JSON](order-fulfillment.json) |
| Order pickup | [Design Level](order-pickup.html#design) | [JSON](order-pickup.json) |

After changing a public example or the renderer, run these commands from the repository root.

```sh
python3 tools/build_examples.py
python3 tools/build_examples.py --check
```

The script generates the HTML boards from the listed JSON models and leaves the models unchanged.
