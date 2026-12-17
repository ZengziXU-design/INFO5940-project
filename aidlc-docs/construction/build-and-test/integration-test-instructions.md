# Integration and user-flow checks

## Repeatable checks without an API key

From the [locked checkout](build-instructions.md), run the API, Streamlit, gateway and personal-key scenarios. The app tests supply controlled model and roster responses. A passing run checks the integration contracts independently of external access.

```sh
uv run --locked pytest -q tests/test_api.py tests/test_ui.py tests/test_connection.py tests/test_personal_openai.py tests/test_codespace.py --hypothesis-seed=20261207
```

Check that a parsed requirement is visible for confirmation, a preview leaves the original schedule intact and confirmation applies the edit once. A stale request cannot modify the session. The exact-five-credit case must offer a three-credit draft and a separate five-credit completion. A newly confirmed two-credit ceiling must retire the old plan.

## Published Cornell data

1. Use the [README example](../../../README.md#try-a-real-cornell-swap). Choose SP27, INFO, 12–15 credits and a mandatory free Friday. Check the displayed credits and time grid, inspect the alternative, cancel its preview and confirm the original week is unchanged. Repeat the preview and confirm once.
2. For an ECE variant, select an undergraduate profile with a preferred lower course number of 2000. Check ECE 3140 against the proposed week. A changed roster may yield a different candidate or a stated blocker. Record the actual course IDs and data date.
3. Separately select SP27, ECE and the interest “chip design” with exactly 3 credits. A four-credit course cannot be active. Increase the maximum to 4 and recheck. Lowering the limit again must invalidate any four-credit selection. An inactive draft may be below the minimum. It cannot exceed the ceiling.

The editor can exercise the solver without inference. For a live conversation, [configure your own credential](../../../README.md#connecting-a-teammate), send the request in chat and check the provider and interpreted fields. Never include keys in evidence. End the test session by closing the app and stopping its launcher.

## Hosted model cases from December 7

Start the local application with Cornell GPT-4o configured. Select Spring 2027 and the listed subjects for each case. Enter the credit range and topics through chat, verify the interpreted fields, and generate the timetable.

| Subjects | Request |
| --- | --- |
| ECE, CS | 12–15 credits in semiconductor physics, chip design including CPU/GPU design, and RTL. Prefer Ithaca and optionally one introductory AI course. |
| HIST | 6–9 credits about modern China and imperial China. |
| MGMT, NBA | 6–9 credits focused on operations management and business strategy. |
| AEM, NBA | 6–9 credits focused on corporate finance, investments and business valuation. |
| HIST | At least 30 credits in modern China and US-China relations. |

For a valid timetable, check the credit total, section meeting times and topic evidence. Check that the summary is under the weekly grid and includes at most three relevant alternatives, their published titles and applicable blockers. For the shortfall case, confirm that no active timetable is generated and that the UI reports the established maximum and missing section times.

Use the README's INFO scenario to verify a live chat, a swap preview and a confirmed change. The summary must continue to describe the active timetable during preview and update after confirmation.
