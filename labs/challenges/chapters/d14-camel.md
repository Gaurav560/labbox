:::step{type=story title="Daily challenge: From snake to camel"}
:::character{name="Ananya" role="Backend developer"}
Ananya's Python API uses `parcel_tracking_id`, and the mobile team's JavaScript expects `parcelTrackingId`. She wants one function that converts every field name on the way out.
:::

:::mission
Solve it in `d14-camel/names.py`, then press Check. The clock started when you opened this challenge: the fastest correct solves are on
the challenge board.
:::
:::

:::step{type=concept title="The idea you need"}
**snake_case** joins lowercase words with `_`; **camelCase** joins them with no separator and capitalises every word after the first. Split on `_`, drop empty pieces (from doubled or leading underscores), and rebuild.

```python
print("tracking_id".split("_"))
print("id".capitalize())
```
:::

:::step{type=predict title="Guess first"}
:::question
What should `to_camel("__parcel__id")` give?
:::
- [x] `parcelId`
- [ ] `ParcelId`
- [ ] `__parcel__id`
:::explain
The empty pieces from the extra underscores are dropped, so it is the same as `parcel_id`.
:::
:::

:::step{type=try title="Try it as you go"}
Run your code on an example in the terminal while you work (the Check runs many more cases):

```bash run
cd /workspace/d14-camel && python3 -c 'from names import to_camel; print(to_camel("parcel_tracking_id"))'
```
:::

:::step{type=task task=to_camel title="From snake to camel" file="d14-camel/names.py" line="1"}
Write `to_camel(name)` in `d14-camel/names.py`: `to_camel("parcel_tracking_id")` returns `"parcelTrackingId"`. The first word stays lowercase, later words are capitalised, and extra underscores are ignored.
:::

:::step{type=recap}
- Split, clean, rebuild: most name conversions work this way.
- Empty pieces come from doubled underscores.
- Convert at the boundary between systems, not everywhere.
:::
