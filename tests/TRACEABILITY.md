# Traceability: SPEC 0.4.0 → tests

Each row names a SPEC item and the tests that check it. Test names are
`module::function` (module = `tests/test_<module>.py`). Modules that need the code
(`run`, `validate`, `casefile`, `gates`, `cli`, `web`) are marked expected-to-fail
until Phase 3b builds the code (SPEC N.7). `static` and `fakes` need no code and pass now.

The expected values come from the SPEC, the prompt files and `specs/*.yaml`, never from
the code. The fake OpenRouter is `tests/fakes.py`; the answers are in
`tests/fixtures/answers/`.

## Part 2. Success criteria

| # | Criterion | Tests |
|---|---|---|
| 1 | 7 successful calls, 4 advocates then 3 judges; retries recorded, not extra agents | run::test_exactly_seven_chat_calls_four_advocates_then_three_judges; run::test_a_repair_resends_the_same_messages_plus_the_answer_and_the_violations (2 attempts, still 7 agents); run::test_failed_attempts_are_counted_in_the_budget; run::test_the_database_holds_the_same_figures (one row per attempt) |
| 2 | Advocate: 5 sections in order, 3 points with valid citations, closing ≤ 120 words | validate::test_good_answers_have_no_violations; validate::test_bad_advocate_answers_are_rejected; validate::test_closing_of_exactly_120_words_is_valid; validate::test_point_without_a_valid_citation_is_rejected; gates G2, G3, G8 tests |
| 3 | Judge: 5 sections, exact verdict, ≥ 2 reasons with valid citations | validate::test_near_miss_verdicts_are_rejected_not_normalized; validate::test_two_reasons_are_enough_for_a_judge; validate::test_bad_judge_answers_are_rejected; validate::test_judge_reason_with_invalid_citation_is_rejected; gates G1, G2, G8 tests |
| 4 | No judge input holds another judge's text | run::test_judges_never_receive_another_judges_output (sent and saved requests, with a repair in flight); gates::test_g4_catches_a_judge_that_saw_another_judges_ruling |
| 5 | Exactly 3 rulings, A, B, C; no combined verdict outside quoted text | run::test_the_protocol_has_the_parts_of_c1_in_order; run::test_all_agent_text_in_the_protocol_sits_between_marks; run::test_the_html_protocol_has_the_marks_of_n5; web::test_the_complete_case_page_shows_three_rulings_side_by_side; gates G5 tests |
| 6 | A judge without a valid verdict shows "No valid ruling", never a verdict | run::test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling; web::test_a_judge_without_a_valid_ruling_is_shown_as_a_failure |
| 7 | Budget per agent and total from OpenRouter; exact sums; database agrees | run::test_budget_json_has_the_shape_of_d_and_exact_sums; run::test_costs_are_summed_exactly_as_decimals; run::test_the_database_holds_the_same_figures; run::test_a_missing_cost_is_read_from_the_generation_record; gates G6 tests |
| 8 | Model ID and prompt version per role in protocol and budget, matching the prompt files | run::test_run_json_has_the_shape_of_c2; run::test_budget_json_has_the_shape_of_d_and_exact_sums; run::test_the_protocol_has_the_parts_of_c1_in_order (header table); run::test_a_per_role_model_override_is_used_and_recorded; gates G7 tests |
| 9 | Cost cap 0 + a paid model anywhere → stop before the first call | run::test_a_paid_model_with_cap_0_stops_before_the_first_call (default and one role); run::test_a_model_with_only_a_completion_price_is_not_free |
| 10 | Website: empty defendant, act or question → error by the field, nothing stored | web::test_an_empty_field_re_shows_the_form_with_422_and_stores_nothing (×3). The "beside the field" placement is not checked: see Gaps |
| 11 | The case page always shows its true state | web::test_a_running_case_shows_deliberating_with_progress_and_refreshes; web::test_the_complete_case_page_shows_three_rulings_side_by_side; web::test_a_judge_without_a_valid_ruling_is_shown_as_a_failure; web::test_an_advocate_failure_shows_incomplete_and_no_verdicts; web::test_a_run_stopped_by_the_quota_says_so_and_shows_no_verdicts; web::test_a_run_stopped_by_an_unavailable_model_says_what_to_check |
| 12 | Nothing the browser receives holds the API key | web::test_the_api_key_is_never_sent_to_the_browser (every page, download, error page and linked asset, bodies and headers); run::test_the_key_appears_nowhere_in_the_evidence; cli::test_run_completes_exits_0_and_prints_the_run_folder |

## Part 5. Known pitfalls

| # | Pitfall | Tests |
|---|---|---|
| 1 | Judge answers in prose | validate::test_bad_judge_answers_are_rejected[bad_judge_prose]; run::test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling |
| 2 | Near-miss verdict | validate::test_near_miss_verdicts_are_rejected_not_normalized (12 forms); validate::test_verdict_with_surrounding_whitespace_is_valid; run::test_a_near_miss_verdict_is_repaired_not_normalized; gates::test_g1_catches_a_near_miss_verdict |
| 3 | Wrong count or order, extra heading, 121-word closing | validate::test_bad_advocate_answers_are_rejected (order, extra heading, 121 words); validate::test_bad_judge_answers_are_rejected[bad_judge_four_sections]; validate::test_wrong_section_order_for_a_judge_is_rejected; validate::test_duplicated_heading_is_rejected; validate::test_closing_of_exactly_120_words_is_valid; gates G2, G3 tests |
| 4 | A point citing nothing, `[F9]`, `[S9E1]` | validate::test_point_without_a_valid_citation_is_rejected ([F9], [F0], [S9E1], [S8E7], [S0E1], none); validate::test_valid_citations_are_accepted; gates::test_g8_catches_a_point_or_reason_without_a_valid_citation |
| 5 | Empty answer, `content: null`, answer only in "reasoning" | run::test_an_empty_answer_is_repaired_and_its_raw_response_saved (null, empty, reasoning only); validate::test_bad_advocate_answers_are_rejected[bad_empty]; validate::test_whitespace_only_answer_is_rejected |
| 6 | Timeout, 5xx, per-minute 429: at most 2 retries with backoff | run::test_transient_http_errors_are_retried_with_backoff (408, 500, 502, 503, 504); run::test_a_timeout_is_retried; run::test_the_second_retry_waits_20_seconds; run::test_after_two_retries_the_run_is_aborted; run::test_retry_after_is_obeyed; run::test_rate_limit_reset_wait_is_capped_at_60_seconds; run::test_a_per_minute_429_is_told_apart_by_the_key_status_and_retried |
| 7 | Daily quota 429: stop at once, never retry | run::test_the_daily_quota_429_stops_at_once (remaining 0, key unreadable); run::test_a_200_with_a_fatal_error_body_stops[429]; web::test_a_run_stopped_by_the_quota_says_so_and_shows_no_verdicts |
| 8 | Free model unavailable / data policy | run::test_404_stops_and_tells_the_human_what_to_check; web::test_a_run_stopped_by_an_unavailable_model_says_what_to_check |
| 9 | `usage.cost` missing | run::test_a_missing_cost_is_read_from_the_generation_record; run::test_when_no_cost_can_be_read_the_run_fails_without_inventing_one |
| 10 | Charge sheet lacks question, defendant or act | run::test_setup_errors_raise_before_any_chat_request_or_folder (missing and empty, ×3); cli::test_run_with_a_charge_sheet_without_a_question_exits_3; web::test_an_empty_field_re_shows_the_form_with_422_and_stores_nothing |
| 11 | An agent writes "overall" or "the tribunal finds" | run::test_an_agent_saying_overall_is_quoted_text_not_a_merge; gates::test_an_agent_saying_overall_does_not_trip_g5; web::test_an_agent_saying_overall_is_not_a_merge_on_the_case_page |
| 12 | Agent text holds HTML or script | run::test_the_escaping_of_agent_html_in_protocol_html; web::test_agent_html_is_escaped_on_the_case_page |
| 13 | Two runs at once | web::test_a_case_while_one_is_running_gets_409_and_stores_nothing |
| 14 | A run crashes halfway | Partly: run::test_an_advocate_that_never_answers_validly_stops_before_the_judges and run::test_one_status_word_everywhere check that files and the database are written and the status is honest when a run ends early. A real crash (the process dies) cannot be caused through the Appendix N interface, and the SPEC does not say what turns a `running` row left by a dead process into `incomplete`: see Gaps |
| 15 | The key leaks into evidence | run::test_the_key_appears_nowhere_in_the_evidence (complete, 401, repair; run folder and database); run::test_saved_requests_are_the_json_bodies_sent. The pre-commit secret scan is a hook, not a pytest test |
| 16 | Windows encoding, curly quotes | casefile::test_curly_quotes_survive_unchanged; casefile::test_every_case_field_appears_verbatim; static::test_charge_sheet_text_is_verbatim_from_the_pack; every test helper reads and writes UTF-8 explicitly |
| 17 | Tests that copy the code | Not a test: a process rule. Honoured by writing every expected value from the SPEC before the code exists (this whole suite), and by the N.7 marks |
| 18 | Prompt drift | static::test_prompt_front_matter_follows_appendix_m; static::test_prompt_changelog_records_the_current_version; static::test_prompt_body_holds_its_profile_verbatim; gates G7 tests. The version-bump rule itself is enforced by `.claude/rules/`, not by pytest |
| 19 | Answer wrapped in a code block | validate::test_bad_advocate_answers_are_rejected[bad_codeblock]; validate::test_judge_code_block_is_rejected; run::test_an_answer_in_a_code_block_is_repaired_not_stripped |

## Appendix J. Gates (each has a good run that passes and a damaged copy that fails)

| Gate | Passes on | Fails on (one damage each) |
|---|---|---|
| (all) | gates::test_check_run_returns_g1_to_g9_in_order; gates::test_a_good_run_passes_every_gate (with and without the database); gates::test_a_run_with_repairs_and_retries_passes_every_gate; cli::test_check_prints_one_pass_line_per_gate_and_exits_0 | cli::test_check_reports_a_failing_gate_and_exits_1 |
| G1 verdict | good run | gates::test_g1_catches_a_near_miss_verdict (3 forms) |
| G2 sections | good run | gates::test_g2_catches_a_misspelled_section; …_a_missing_judge_section; …_an_extra_heading; …_an_empty_section |
| G3 closing | good run | gates::test_g3_catches_a_closing_over_120_words |
| G4 isolation | good run; incomplete and aborted runs | gates::test_g4_catches_a_judge_that_saw_another_judges_ruling; gates::test_g4_catches_an_advocate_that_saw_another_advocates_argument |
| G5 no-merge | good run; pitfall 11 run; incomplete run (3 blocks); aborted run (0 blocks) | gates::test_g5_catches_a_forbidden_word_in_protocol_md (all 7 phrases); …_in_protocol_html; …_a_fourth_ruling_block_in_protocol_md; …_a_missing_ruling_block_in_protocol_md; …_a_fourth_ruling_element_in_protocol_html. Case page: web tests |
| G6 budget | good run (with database) | gates::test_g6_catches_totals_that_do_not_add_up; …_attempts_that_do_not_add_up_to_their_agent; …_a_cost_that_does_not_add_up; …_a_database_that_disagrees_with_the_budget; cli::test_check_compares_the_database_when_given. And gates::test_g6_ignores_the_database_when_no_path_is_given (N.4) |
| G7 versions | good run; an unchanged copy of the repo | gates::test_g7_catches_a_version_or_hash_that_does_not_match_the_prompts (run.json version, run.json hash, budget version, protocol version); gates::test_g7_catches_a_prompt_file_changed_after_the_run |
| G8 citations | good run; a run with `Guess:` removed | gates::test_g8_catches_a_point_or_reason_without_a_valid_citation (S9E1, S8E7, F9, none; advocate and judge) |
| G9 fidelity | gates::test_g9_passes_on_an_unchanged_copy_of_the_repo; static::test_charge_sheet_text_is_verbatim_from_the_pack; static::test_output_format_instructions_are_verbatim_from_the_pack | gates::test_g9_catches_a_spec_text_that_drifted_from_the_pack (a fact, the case ID, an instruction) |

## Appendix E. Error handling (one row each)

| Row | Tests |
|---|---|
| Setup error: missing key, bad config, unknown role, model not set or not listed, no defendant/act/question → before any chat request and any folder; exit 3 | run::test_setup_errors_raise_before_any_chat_request_or_folder (11 cases); cli::test_run_without_a_key_exits_3_before_any_request; cli::test_run_with_a_charge_sheet_without_a_question_exits_3; cli::test_run_with_a_model_not_set_exits_3 |
| Pre-flight: price above the cap, or < 7 free requests → no chat, no folder, `aborted`, exit 2 | run::test_a_paid_model_with_cap_0_stops_before_the_first_call; run::test_a_paid_model_whose_worst_case_passes_the_cap_stops; run::test_fewer_than_7_free_requests_left_stops_before_the_first_call; run::test_exactly_7_free_requests_left_is_enough; cli::test_run_with_too_little_free_quota_exits_2 |
| 401 / 402 → stop, no retry, `aborted`, exit 3 | run::test_401_and_402_stop_without_retry_exit_3; run::test_a_200_with_a_fatal_error_body_stops[401] |
| 404 → stop, no retry, `aborted`, exit 2, reason names model ID and privacy settings | run::test_404_stops_and_tells_the_human_what_to_check; run::test_a_200_with_a_fatal_error_body_stops[404] |
| 429 → read `/key`; remaining 0 or unreadable = daily: stop, "stopped: free quota used up", exit 2 | run::test_the_daily_quota_429_stops_at_once (both); run::test_a_per_minute_429_is_told_apart_by_the_key_status_and_retried |
| 408, per-minute 429, 5xx, timeout → retry at most 2×; Retry-After, X-RateLimit-Reset ≤ 60 s, else 5 s then 20 s; still failing → `aborted`, exit 2 | run::test_transient_http_errors_are_retried_with_backoff; run::test_a_timeout_is_retried; run::test_the_second_retry_waits_20_seconds; run::test_retry_after_is_obeyed; run::test_rate_limit_reset_wait_is_capped_at_60_seconds; run::test_after_two_retries_the_run_is_aborted |
| 200 with an `error` object → as its code | run::test_a_200_with_an_error_body_is_handled_as_its_code; run::test_a_200_with_a_fatal_error_body_stops |
| Cost missing and `/generation` fails → `aborted`, "cost not reported", exit 2 | run::test_when_no_cost_can_be_read_the_run_fails_without_inventing_one |
| Answer fails parsing → repair: same messages + assistant answer + user violations; ≤ 3 attempts | run::test_a_repair_resends_the_same_messages_plus_the_answer_and_the_violations; run::test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling; run::test_the_hard_limit_is_21_requests |
| Advocate invalid after 3 → no judges, files and database written, `incomplete`, exit 1 | run::test_an_advocate_that_never_answers_validly_stops_before_the_judges; web::test_an_advocate_failure_shows_incomplete_and_no_verdicts |
| Judge invalid after 3 → others kept, "No valid ruling (failed after 3 attempts)", `incomplete`, exit 1 | run::test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling; cli::test_run_with_a_judge_that_never_rules_exits_1 |
| Complete → exit 0; at most 21 requests | run::test_a_good_run_is_complete_and_writes_its_folder; run::test_one_status_word_everywhere; run::test_the_hard_limit_is_21_requests |

## Appendix H.4. Feedback states

| State | Tests |
|---|---|
| empty docket: "No cases yet" | web::test_home_page_shows_the_prefilled_form_and_an_empty_docket; web::test_the_docket_links_past_cases (gone once a case exists) |
| deliberating: progress by agent | web::test_a_running_case_shows_deliberating_with_progress_and_refreshes ("The Tribunal is deliberating", "Advocates 3 of 4", "Judges 0 of 3", refresh every 5 s, no verdict) |
| complete | web::test_the_complete_case_page_shows_three_rulings_side_by_side |
| incomplete: "No valid ruling", with the reason | web::test_a_judge_without_a_valid_ruling_is_shown_as_a_failure; web::test_an_advocate_failure_shows_incomplete_and_no_verdicts |
| stopped: the cause and what to do | web::test_a_run_stopped_by_the_quota_says_so_and_shows_no_verdicts; web::test_a_run_stopped_by_an_unavailable_model_says_what_to_check (the "what to do" wording is not fixed by the SPEC, so only the cause is checked) |
| server error: "Something went wrong; nothing was recorded as a verdict" | **Not tested.** The SPEC gives the wording but no way to cause a server error through the Appendix N interface, and no HTTP status. See Gaps |

## Other appendices

| Item | Tests |
|---|---|
| A: message order, shared case file, body only, fixed argument order and headings | run::test_advocate_messages_follow_appendix_a; run::test_judge_messages_follow_appendix_a; run::test_the_case_file_is_shared_and_its_hash_recorded; run::test_only_the_prompt_body_is_sent |
| A.1: case-file rendering | casefile (all 12 tests) |
| B, B.3, B.4: formats, citations, word count | validate (all 22 tests); static::test_output_formats_match_appendix_b |
| C: run folder, raw files per attempt, HTTP retries are not attempts | run::test_a_good_run_is_complete_and_writes_its_folder; run::test_saved_requests_are_the_json_bodies_sent; run::test_transient_http_errors_are_retried_with_backoff |
| C.1: protocol parts, marks, aborted protocol | run::test_the_protocol_has_the_parts_of_c1_in_order; run::test_all_agent_text_in_the_protocol_sits_between_marks; run::test_an_aborted_run_has_no_bench_and_no_rulings |
| C.2: run.json | run::test_run_json_has_the_shape_of_c2; run::test_a_modified_charge_sheet_is_flagged; run::test_an_advocate_that_never_answers_validly_stops_before_the_judges (attempts 0) |
| C.3: one status word everywhere | run::test_one_status_word_everywhere |
| D: budget.json | run::test_budget_json_has_the_shape_of_d_and_exact_sums; run::test_failed_attempts_are_counted_in_the_budget; run::test_costs_are_summed_exactly_as_decimals |
| F: cap, bound, during-run cap, quota, "free" means both prices "0", at most 4 at once | run cost and quota tests; run::test_no_new_call_starts_once_the_cap_is_passed; run::test_advocates_and_judges_run_in_parallel_at_most_4_at_once. "At most 15 a minute" is not tested: see Gaps |
| G: model IDs only in config | static::test_no_openrouter_model_id_appears_in_src (+ 3 detector self-tests); run::test_a_per_role_model_override_is_used_and_recorded |
| H.1–H.3, H.5: flow, hierarchy, routes | web (all 16 tests) |
| H.6: database tables and columns | run::test_the_database_holds_the_same_figures; run::test_no_database_is_written_when_db_path_is_none; web::test_a_valid_submission_redirects_303_and_stores_the_case |
| I: visual direction | **Not tested**: the SPEC leaves it to human judgement ("judged by the human against this paragraph") |
| M: prompt file format | static prompt tests (7 tests, most per role) |
| N.1: CLI | cli (all 13 tests) |
| N.6: the fake LLM | fakes (all 18 tests) prove the fake itself |
| Part 4 "review checks design", "acceptance" | **Not testable by pytest**: they are human and reviewer steps in the pull request |

## Gaps (assertions left out because the SPEC is silent)

These are listed in full in the Phase 3a report; in short: the server-error trigger and
status; where exactly "beside the field" is; what the stop reason says for a cost-cap stop
during a run, and its status; how a `running` row left by a crash becomes `incomplete`;
whether a point citing one valid and one invalid tag is valid; whether `S7E8` (a season-7
episode that does not exist) is inside "S1E1 to S8E6"; text before the first heading; the
`Role` column's wording; the per-minute pacing ("15 a minute"), which needs a clock the
tests cannot move; the `allowed_sources` lines of `charge_sheet.yaml`, which are not verbatim
from the pack, so G9 "every text" cannot hold for them.
