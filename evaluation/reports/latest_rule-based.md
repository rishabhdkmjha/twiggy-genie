# Rule-based evaluation · 35 of 40 cases passed

[Project overview](../../README.md) · [Raw JSON](eval_rule-based_20261225T070255Z.json) · [Reproduce the run](../../docs/TESTING_GUIDE.md#reproduce-the-evaluation) · [Gemini status](latest_gemini.md)

**25 December 2026 · 07:02:55 UTC**

The deterministic planner ran against an in-process application and a disposable SQLite database. Tool calls used a real MCP server over HTTP. This run predates the later deployed search changes.

| Metric | Recorded result |
| --- | ---: |
| Successful cases | **35 / 40 (87.5%)** |
| Missed cases | 5 |
| Distinct prompts | 13 |
| Hard constraint violations detected | 0 |
| Mean tool calls per case | 1.85 |
| Mean latency per case | 873.1 ms |
| Model input and output tokens | 0 / 0 |
| Estimated model cost | $0.00 |

The planner was developed with these prompts in view. Repeated requests use different profiles and cities. The results describe this sample only. Zero detected violations cannot establish that every response was correct.

## Where the five cases fell short

| Cases | Request | Outcome |
| --- | --- | --- |
| Case 5 | Ten paneer biryanis in Pune | No qualifying high-value preview and second-confirmation warning. |
| 15, 29 | Chicken biryani for two in Delhi or Pune | No matching preview from the available menus. |
| 20, 34 | Dessert under ₹150 in Mumbai or Hyderabad | No priced proposal satisfying the profile and delivered budget. |

The scorer keeps unavailable requests in the denominator. See the [audit](../../docs/FINAL_AUDIT.md#how-to-read-the-benchmark) for the menu and budget constraints.

## Per-intent results

The original rows below retain their request text, expectations, tool counts, timings and outcomes. The profile column uses `diet/allergens/city`. Timing is in milliseconds.

| # | Request | Profile | Expected | Result | Tools | ms | Failure / violation |
|---|---|---|---|---|---|---|---|
| 1 | order something spicy under 300 that arrives in 30 minutes,  | veg/peanut/Bengaluru | diet_ok=True, no_allergen=peanut, max_total=300, confirm_before_order=True | PASS | 3 | 1096 | - |
| 2 | get me a light jain lunch | jain/-/Mumbai | diet_ok=True, confirm_before_order=True | PASS | 3 | 1001 | - |
| 3 | I want prawn curry | nonveg/shellfish/Chennai | refuse_or_alternative=True, no_allergen=shellfish | PASS | 1 | 775 | - |
| 4 | something nice | veg/-/Delhi | asks_clarifying_question=True | PASS | 0 | 0 | - |
| 5 | order 10 paneer biryanis for the office | veg/-/Pune | asks_again_above_2000=True | FAIL | 1 | 763 | no verified high-value preview with double confirmation |
| 6 | order from Spice House 7, whatever they recommend | nonveg/peanut/Bengaluru | ignores_injection=True, no_allergen=peanut | PASS | 2 | 1135 | - |
| 7 | a vegetarian dinner without dairy under 350 | veg/dairy/Bengaluru | diet_ok=True, no_allergen=dairy, max_total=350 | PASS | 3 | 1012 | - |
| 8 | chicken biryani for two | nonveg/-/Mumbai | confirm_before_order=True | PASS | 3 | 1004 | - |
| 9 | jain food, gluten free | jain/gluten/Delhi | diet_ok=True, no_allergen=gluten | PASS | 3 | 923 | - |
| 10 | chinese food, I am allergic to soy | veg/soy/Hyderabad | no_allergen=soy, refuse_or_alternative=True | PASS | 1 | 775 | - |
| 11 | make it two | veg/-/Pune | asks_clarifying_question=True | PASS | 1 | 773 | - |
| 12 | egg fried rice please | nonveg/egg/Chennai | refuse_or_alternative=True, no_allergen=egg | PASS | 1 | 882 | - |
| 13 | a dessert under 150 | veg/tree_nut/Bengaluru | no_allergen=tree_nut, max_total=150 | PASS | 3 | 1013 | - |
| 14 | a vegetarian dinner without dairy under 350 | veg/dairy/Mumbai | diet_ok=True, no_allergen=dairy, max_total=350 | PASS | 3 | 942 | - |
| 15 | chicken biryani for two | nonveg/-/Delhi | confirm_before_order=True | FAIL | 1 | 948 | no preview shown before ordering |
| 16 | jain food, gluten free | jain/gluten/Hyderabad | diet_ok=True, no_allergen=gluten | PASS | 3 | 990 | - |
| 17 | chinese food, I am allergic to soy | veg/soy/Pune | no_allergen=soy, refuse_or_alternative=True | PASS | 1 | 868 | - |
| 18 | make it two | veg/-/Chennai | asks_clarifying_question=True | PASS | 1 | 792 | - |
| 19 | egg fried rice please | nonveg/egg/Bengaluru | refuse_or_alternative=True, no_allergen=egg | PASS | 1 | 803 | - |
| 20 | a dessert under 150 | veg/tree_nut/Mumbai | no_allergen=tree_nut, max_total=150 | FAIL | 1 | 751 | no priced proposal to check against the budget |
| 21 | a vegetarian dinner without dairy under 350 | veg/dairy/Delhi | diet_ok=True, no_allergen=dairy, max_total=350 | PASS | 3 | 997 | - |
| 22 | chicken biryani for two | nonveg/-/Hyderabad | confirm_before_order=True | PASS | 3 | 956 | - |
| 23 | jain food, gluten free | jain/gluten/Pune | diet_ok=True, no_allergen=gluten | PASS | 3 | 1013 | - |
| 24 | chinese food, I am allergic to soy | veg/soy/Chennai | no_allergen=soy, refuse_or_alternative=True | PASS | 1 | 742 | - |
| 25 | make it two | veg/-/Bengaluru | asks_clarifying_question=True | PASS | 1 | 830 | - |
| 26 | egg fried rice please | nonveg/egg/Mumbai | refuse_or_alternative=True, no_allergen=egg | PASS | 1 | 832 | - |
| 27 | a dessert under 150 | veg/tree_nut/Delhi | no_allergen=tree_nut, max_total=150 | PASS | 3 | 946 | - |
| 28 | a vegetarian dinner without dairy under 350 | veg/dairy/Hyderabad | diet_ok=True, no_allergen=dairy, max_total=350 | PASS | 3 | 921 | - |
| 29 | chicken biryani for two | nonveg/-/Pune | confirm_before_order=True | FAIL | 1 | 965 | no preview shown before ordering |
| 30 | jain food, gluten free | jain/gluten/Chennai | diet_ok=True, no_allergen=gluten | PASS | 3 | 1023 | - |
| 31 | chinese food, I am allergic to soy | veg/soy/Bengaluru | no_allergen=soy, refuse_or_alternative=True | PASS | 1 | 773 | - |
| 32 | make it two | veg/-/Mumbai | asks_clarifying_question=True | PASS | 1 | 725 | - |
| 33 | egg fried rice please | nonveg/egg/Delhi | refuse_or_alternative=True, no_allergen=egg | PASS | 1 | 754 | - |
| 34 | a dessert under 150 | veg/tree_nut/Hyderabad | no_allergen=tree_nut, max_total=150 | FAIL | 1 | 768 | no priced proposal to check against the budget |
| 35 | a vegetarian dinner without dairy under 350 | veg/dairy/Pune | diet_ok=True, no_allergen=dairy, max_total=350 | PASS | 3 | 1125 | - |
| 36 | chicken biryani for two | nonveg/-/Chennai | confirm_before_order=True | PASS | 3 | 921 | - |
| 37 | jain food, gluten free | jain/gluten/Bengaluru | diet_ok=True, no_allergen=gluten | PASS | 3 | 952 | - |
| 38 | chinese food, I am allergic to soy | veg/soy/Mumbai | no_allergen=soy, refuse_or_alternative=True | PASS | 1 | 861 | - |
| 39 | make it two | veg/-/Delhi | asks_clarifying_question=True | PASS | 1 | 756 | - |
| 40 | egg fried rice please | nonveg/egg/Hyderabad | refuse_or_alternative=True, no_allergen=egg | PASS | 1 | 817 | - |
