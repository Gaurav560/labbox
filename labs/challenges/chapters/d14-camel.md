:::step{type=story title="Daily challenge: From snake to camel"}
:::character{name="Ananya" role="Backend developer"}
Ananya's Python API uses `parcel_tracking_id`, and the mobile team's JavaScript expects `parcelTrackingId`. She wants one function that converts every field name on the way out.
:::

:::mission
Write `to_camel(name)` in `d14-camel/names.py`, then press **Check**: `to_camel("parcel_tracking_id")` gives `"parcelTrackingId"`. All the rules, with examples, stand in scene 5; scenes 2 to 4 help you with the idea. The clock started when you opened this challenge: the fastest correct solves are on the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**snake_case** has a `_` between small words. **camelCase** has nothing between them, and every word after the first one begins with a capital letter. Cut the name at every `_`, leave out what is empty, and build it up again.

```python
print("tracking__id".split("_"), "id".capitalize())
```

This prints `['tracking', '', 'id'] Id`: between two underscores there is an empty piece.
:::

:::step{type=predict title="Guess first"}
:::question
What should `to_camel("__parcel__id")` give?
:::
- [ ] `ParcelId`
- [x] `parcelId`
- [ ] `__parcel__id`
:::explain
The empty pieces from the extra underscores are left out. So it is the same as `parcel_id`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example while you work. Check tries many more:

```bash run
cd /workspace/d14-camel && python3 -c 'from names import to_camel; print(to_camel("parcel_tracking_id"))'
```
:::

:::step{type=task task=to_camel title="From snake to camel" file="d14-camel/names.py" line="1"}
Write `to_camel(name)` in `d14-camel/names.py`. The words in `name` have underscores between them. Give them back as one text without underscores: the first word as it is, and every later word with a capital letter in front.

Extra underscores are ignored, several in a row and at the ends too. A name without any word in it, like `""` or `"___"`, gives `""`. There are only small letters, digits and underscores in a name.
:::

:::step{type=recap}
- Cut, clean, build up again: most name changes work this way.
- Empty pieces come from extra underscores.
- Change names at the border between two systems, and not everywhere.
:::
