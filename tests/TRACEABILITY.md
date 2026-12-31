# Traceability: SPEC 0.11.0 → tests

Each row names a SPEC item and the tests that check it. Test names are
`module::function` (module = `tests/test_<module>.py`). Modules that need the code
(`run`, `validate`, `casefile`, `gates`, `cli`, `web`) are marked expected-to-fail
until Phase 3b builds the code (SPEC N.7). `static` and `fakes` need no code and pass now.

The expected values come from the SPEC, the prompt files and `specs/*.yaml`, never from
the code. The fake OpenRouter, the fake clock and the fake sleep are in `tests/fakes.py`;
the answers are in `tests/fixtures/answers/`. The fake sleep moves the fake clock forward
(N.2), and the clock starts at 2026-12-21T14:03:22Z, so run IDs and waits are exact.

## Part 2. Success criteria

| # | Criterion | Tests |
|---|---|---|
| 1 | 7 successful calls, 4 advocates then 3 judges; retries recorded, not extra agents | run::test_exactly_seven_chat_calls_four_advocates_then_three_judges; run::test_a_repair_resends_the_same_messages_plus_the_answer_and_the_violations (2 attempts, still 7 agents); run::test_failed_attempts_are_counted_in_the_budget; run::test_the_database_holds_the_same_figures (one row per attempt) |
| 2 | Advocate: 5 sections in order, 3 points with valid citations, closing ≤ 120 words | validate::test_good_answers_have_no_violations; validate::test_bad_advocate_answers_are_rejected; validate::test_closing_of_exactly_120_words_is_valid; validate::test_point_without_a_valid_citation_is_rejected; gates G2, G3, G8 tests |
| 3 | Judge: 5 sections, exact verdict, ≥ 2 reasons with valid citations | validate::test_near_miss_verdicts_are_rejected_not_normalized; validate::test_two_reasons_are_enough_for_a_judge; validate::test_bad_judge_answers_are_rejected; validate::test_judge_reason_with_invalid_citation_is_rejected; gates G1, G2, G8 tests |
| 4 | No judge input holds another judge's text | run::test_judges_never_receive_another_judges_output (sent and saved requests, with a repair in flight); gates::test_g4_catches_a_judge_that_saw_another_judges_ruling; gates::test_g4_matches_paragraphs_with_whitespace_collapsed |
| 5 | Exactly 3 rulings, A, B, C; no combined verdict outside quoted text | run::test_the_protocol_has_the_parts_of_c1_in_order; run::test_all_agent_text_in_the_protocol_sits_between_marks; run::test_the_html_protocol_has_the_marks_of_n5; run::test_bench_cells_in_protocol_html_carry_data_bench_never_data_ruling; web::test_the_complete_case_page_shows_three_rulings_side_by_side; web::test_the_case_page_shows_the_verdicts_as_the_bench; gates G5 tests |
| 6 | A judge without a valid verdict shows "No valid ruling", never a verdict | run::test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling; web::test_a_judge_without_a_valid_ruling_is_shown_as_a_failure |
| 7 | Budget per agent and total from OpenRouter; exact sums; database agrees | run::test_budget_json_has_the_shape_of_d_and_exact_sums; run::test_costs_are_summed_exactly_as_decimals; run::test_the_database_holds_the_same_figures; run::test_a_missing_cost_is_read_from_the_generation_record; run::test_unreported_cached_tokens_are_null_not_zero; run::test_a_retried_request_has_a_calls_row_but_no_budget_entry; gates G6 tests (incl. gates::test_g6_does_not_compare_requests_without_an_answer) |
| 8 | Model ID and prompt version per role in protocol and budget, matching the prompt files | run::test_run_json_has_the_shape_of_c2; run::test_budget_json_has_the_shape_of_d_and_exact_sums; run::test_the_protocol_has_the_parts_of_c1_in_order (header table, Role column = role ID); run::test_a_per_role_model_override_is_used_and_recorded; gates G7 tests |
| 9 | Cost cap 0 + a paid model anywhere → stop before the first call | run::test_a_paid_model_with_cap_0_stops_before_the_first_call (default and one role); run::test_a_model_with_only_a_completion_price_is_not_free |
| 10 | Website: empty defendant, act or question → error by the field, nothing stored | web::test_an_empty_field_re_shows_the_form_with_422_and_stores_nothing (×3, with `id="<field>-error"` and `aria-describedby`); web::test_a_field_left_out_is_treated_as_empty (×3) |
| 11 | The case page always shows its true state | web::test_a_running_case_shows_deliberating_with_progress_and_refreshes; web::test_judge_progress_is_counted_from_valid_calls; web::test_the_complete_case_page_shows_three_rulings_side_by_side; web::test_a_judge_without_a_valid_ruling_is_shown_as_a_failure; web::test_an_advocate_failure_shows_incomplete_and_no_verdicts; web::test_a_run_stopped_by_the_quota_says_so_and_shows_no_verdicts; web::test_a_run_stopped_by_an_unavailable_model_says_what_to_check; web::test_a_run_stopped_at_pre_flight_shows_the_stopped_state; web::test_a_run_left_running_becomes_incomplete_when_the_website_starts; web::test_an_unknown_case_gives_404_no_such_case |
| 12 | Nothing the browser receives holds the API key | web::test_the_api_key_is_never_sent_to_the_browser (every page, download, error page and linked asset, bodies and headers); run::test_the_key_appears_nowhere_in_the_evidence; cli::test_run_completes_exits_0_and_prints_the_run_folder |

## Part 5. Known pitfalls

| # | Pitfall | Tests |
|---|---|---|
| 1 | Judge answers in prose | validate::test_bad_judge_answers_are_rejected[bad_judge_prose]; run::test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling |
| 2 | Near-miss verdict | validate::test_near_miss_verdicts_are_rejected_not_normalized (12 forms); validate::test_verdict_with_surrounding_whitespace_is_valid; run::test_a_near_miss_verdict_is_repaired_not_normalized; gates::test_g1_catches_a_near_miss_verdict |
| 3 | Wrong count or order, extra heading, 121-word closing, text before the first heading | validate::test_bad_advocate_answers_are_rejected (order, extra heading, 121 words); validate::test_bad_judge_answers_are_rejected[bad_judge_four_sections]; validate::test_wrong_section_order_for_a_judge_is_rejected; validate::test_duplicated_heading_is_rejected; validate::test_closing_of_exactly_120_words_is_valid; validate::test_text_before_the_first_heading_is_rejected (B.5); gates G2, G3 tests |
| 4 | A point citing nothing, `[F9]`, `[S9E1]` | validate::test_point_without_a_valid_citation_is_rejected ([F9], [F0], [S9E1], [S8E7], [S0E1], none); validate::test_an_episode_that_does_not_exist_is_rejected ([S7E8], [S1E11], [S6E11], [S7E10]); validate::test_one_invalid_tag_next_to_a_valid_one_is_rejected; validate::test_an_invalid_tag_outside_the_points_is_rejected; validate::test_valid_citations_are_accepted (incl. [S3E10], [S6E10], [S7E7]); gates::test_g8_catches_a_point_or_reason_without_a_valid_citation |
| 5 | Empty answer, `content: null`, answer only in "reasoning" | run::test_an_empty_answer_is_repaired_and_its_raw_response_saved (null, empty, reasoning only); validate::test_bad_advocate_answers_are_rejected[bad_empty]; validate::test_whitespace_only_answer_is_rejected |
| 6 | Timeout, 5xx, per-minute 429: at most 2 retries with backoff | run::test_transient_http_errors_are_retried_with_backoff (408, 500, 502, 503, 504); run::test_a_timeout_is_retried; run::test_the_second_retry_waits_20_seconds; run::test_after_two_retries_the_run_is_aborted; run::test_retry_after_is_obeyed; run::test_retry_after_is_capped_at_60_seconds; run::test_rate_limit_reset_is_milliseconds_since_the_epoch; run::test_rate_limit_reset_wait_is_capped_at_60_seconds; run::test_a_per_minute_429_is_told_apart_by_the_key_status_and_retried |
| 7 | Daily quota 429: stop at once, never retry | run::test_the_daily_quota_429_stops_at_once (remaining 0, key unreadable); run::test_a_200_with_a_fatal_error_body_stops[429]; web::test_a_run_stopped_by_the_quota_says_so_and_shows_no_verdicts |
| 8 | Free model unavailable / data policy | run::test_404_stops_and_tells_the_human_what_to_check; run::test_a_failed_request_is_recorded_as_http_status_and_message; web::test_a_run_stopped_by_an_unavailable_model_says_what_to_check |
| 9 | `usage.cost` missing | run::test_a_missing_cost_is_read_from_the_generation_record; run::test_when_no_cost_can_be_read_the_run_fails_without_inventing_one |
| 10 | Charge sheet lacks question, defendant or act | run::test_setup_errors_raise_before_any_chat_request_or_folder (missing and empty, ×3); cli::test_run_with_a_charge_sheet_without_a_question_exits_3; web::test_an_empty_field_re_shows_the_form_with_422_and_stores_nothing; web::test_a_field_left_out_is_treated_as_empty |
| 11 | An agent writes "overall" or "the tribunal finds" | run::test_an_agent_saying_overall_is_quoted_text_not_a_merge; gates::test_an_agent_saying_overall_does_not_trip_g5; web::test_an_agent_saying_overall_is_not_a_merge_on_the_case_page |
| 12 | Agent text holds HTML or script | run::test_the_escaping_of_agent_html_in_protocol_html; web::test_agent_html_is_escaped_on_the_case_page |
| 13 | Two runs at once | web::test_a_case_while_one_is_running_gets_409_and_stores_nothing |
| 14 | A run crashes halfway | web::test_a_run_left_running_becomes_incomplete_when_the_website_starts (H.4.1: a `running` row becomes `incomplete`, "interrupted: the server stopped during the run", when the website starts); web::test_interrupted_runs_are_converted_at_startup_before_any_request (0.7.0: at the app's startup, before the first request; a row added after the app is built but before it starts is still converted); run::test_an_advocate_that_never_answers_validly_stops_before_the_judges and run::test_one_status_word_everywhere (files and database are written and the status is honest when a run ends early). Killing the process itself cannot be done through Appendix N |
| 15 | The key leaks into evidence | run::test_the_key_appears_nowhere_in_the_evidence (complete, 401, repair; run folder and database); run::test_saved_requests_are_the_json_bodies_sent. The pre-commit secret scan is a hook, not a pytest test |
| 16 | Windows encoding, curly quotes | casefile::test_curly_quotes_survive_unchanged; casefile::test_every_case_field_appears_verbatim; static::test_charge_sheet_text_is_verbatim_from_the_pack; every test helper reads and writes UTF-8 explicitly |
| 17 | Tests that copy the code | Not a test: a process rule. Honoured by writing every expected value from the SPEC before the code exists (this whole suite), and by the N.7 marks |
| 18 | Prompt drift | static::test_prompt_front_matter_follows_appendix_m; static::test_prompt_changelog_records_the_current_version; static::test_prompt_body_holds_its_profile_verbatim; gates G7 tests; cli::test_check_uses_the_current_directory_as_the_repo_root. The version-bump rule itself is enforced by `.claude/rules/`, not by pytest |
| 19 | Answer wrapped in a code block | validate::test_bad_advocate_answers_are_rejected[bad_codeblock]; validate::test_judge_code_block_is_rejected; run::test_an_answer_in_a_code_block_is_repaired_not_stripped |

## Appendix J. Gates (each has a good run that passes and a damaged copy that fails)

| Gate | Passes on | Fails on (one damage each) |
|---|---|---|
| (all) | gates::test_check_run_returns_g1_to_g9_in_order; gates::test_a_good_run_passes_every_gate (with and without the database); gates::test_a_run_with_repairs_and_retries_passes_every_gate; cli::test_check_prints_one_pass_line_per_gate_and_exits_0 | cli::test_check_reports_a_failing_gate_and_exits_1 |
| G1 verdict | good run | gates::test_g1_catches_a_near_miss_verdict (3 forms); gates::test_g1_g2_g3_g8_read_the_final_output_of_each_role[G1] (only `raw/judge_a.md` damaged) |
| G2 sections | good run | gates::test_g2_catches_a_misspelled_section; …_a_missing_judge_section; …_an_extra_heading; …_an_empty_section; gates::test_g1_g2_g3_g8_read_the_final_output_of_each_role[G2] |
| G3 closing | good run | gates::test_g3_catches_a_closing_over_120_words; gates::test_g1_g2_g3_g8_read_the_final_output_of_each_role[G3] |
| G4 isolation | good run; incomplete and aborted runs; gates::test_g4_ignores_shared_short_lines (`## Doubt`, a verdict) | gates::test_g4_catches_a_judge_that_saw_another_judges_ruling; gates::test_g4_catches_an_advocate_that_saw_another_advocates_argument; gates::test_g4_matches_paragraphs_with_whitespace_collapsed |
| G5 no-merge | good run; pitfall 11 run; incomplete run (3 blocks); aborted run (0 blocks) | gates::test_g5_catches_a_forbidden_word_in_protocol_md (all 7 phrases); …_in_protocol_html; …_a_fourth_ruling_block_in_protocol_md; …_a_missing_ruling_block_in_protocol_md; …_a_fourth_ruling_element_in_protocol_html. `data-bench` cells: run::test_bench_cells_in_protocol_html_carry_data_bench_never_data_ruling; case page: web tests |
| G6 budget | good run (with database); gates::test_g6_does_not_compare_requests_without_an_answer (a retried 503, a retried timeout, a 404 stop: their no-answer rows are not compared, 0.7.0); gates::test_a_run_with_repairs_and_retries_passes_every_gate | gates::test_g6_catches_totals_that_do_not_add_up; …_attempts_that_do_not_add_up_to_their_agent; …_a_cost_that_does_not_add_up; …_a_database_that_disagrees_with_the_budget; cli::test_check_compares_the_database_when_given. And gates::test_g6_ignores_the_database_when_no_path_is_given (N.4) |
| G7 versions | good run; an unchanged copy of the repo | gates::test_g7_catches_a_version_or_hash_that_does_not_match_the_prompts (run.json version, run.json hash, budget version, protocol version); gates::test_g7_catches_a_prompt_file_changed_after_the_run; cli::test_check_uses_the_current_directory_as_the_repo_root |
| G8 citations | good run; a run with `Guess:` removed | gates::test_g8_catches_a_point_or_reason_without_a_valid_citation (S9E1, S8E7, F9, none; advocate and judge); gates::test_g1_g2_g3_g8_read_the_final_output_of_each_role[G8] (S7E8) |
| G9 fidelity | gates::test_g9_passes_on_an_unchanged_copy_of_the_repo; gates::test_g9_ignores_id_values_schema_version_and_comments; static::test_charge_sheet_text_is_verbatim_from_the_pack (every string except `id` values and `schema_version`, `allowed_sources` included); static::test_the_g9_scope_covers_allowed_sources_and_skips_ids; static::test_output_format_instructions_are_verbatim_from_the_pack | gates::test_g9_catches_a_spec_text_that_drifted_from_the_pack (a fact, the title, both `allowed_sources` lines, an instruction) |

## Appendix E. Error handling (one row each)

| Row | Tests |
|---|---|
| Setup error: missing key, bad config, unknown role, model not set or not listed, no defendant/act/question → before any chat request and any folder; exit 3 | run::test_setup_errors_raise_before_any_chat_request_or_folder (11 cases); cli::test_run_without_a_key_exits_3_before_any_request; cli::test_run_with_an_empty_key_exits_3_before_any_request; cli::test_run_with_an_empty_key_in_the_env_file_exits_3; cli::test_run_with_a_charge_sheet_without_a_question_exits_3; cli::test_run_with_a_model_not_set_exits_3 |
| Pre-flight: price above the cap, or < 7 free requests → no chat, no folder, `aborted`, exit 2 | run::test_a_paid_model_with_cap_0_stops_before_the_first_call; run::test_a_paid_model_whose_worst_case_passes_the_cap_stops; run::test_fewer_than_7_free_requests_left_stops_before_the_first_call; run::test_exactly_7_free_requests_left_is_enough; cli::test_run_with_too_little_free_quota_exits_2; web::test_a_run_stopped_at_pre_flight_shows_the_stopped_state |
| 401 / 402 → stop, no retry, `aborted`, exit 3 | run::test_401_and_402_stop_without_retry_exit_3; run::test_a_200_with_a_fatal_error_body_stops[401]; run::test_a_401_or_402_on_the_key_status_stops_with_exit_3 (F) |
| 404 → stop, no retry, `aborted`, exit 2, reason names model ID and privacy settings | run::test_404_stops_and_tells_the_human_what_to_check; run::test_a_200_with_a_fatal_error_body_stops[404] |
| 429 → read `/key`; remaining 0 or unreadable = daily: stop, "stopped: free quota used up", exit 2 | run::test_the_daily_quota_429_stops_at_once (both); run::test_a_per_minute_429_is_told_apart_by_the_key_status_and_retried |
| 408, per-minute 429, 5xx, timeout → retry at most 2×; Retry-After (s), X-RateLimit-Reset (ms since the epoch), else 5 s then 20 s; no wait over 60 s; still failing → `aborted`, exit 2 | run::test_transient_http_errors_are_retried_with_backoff; run::test_a_timeout_is_retried; run::test_the_second_retry_waits_20_seconds; run::test_retry_after_is_obeyed; run::test_retry_after_is_capped_at_60_seconds; run::test_rate_limit_reset_is_milliseconds_since_the_epoch; run::test_rate_limit_reset_wait_is_capped_at_60_seconds; run::test_after_two_retries_the_run_is_aborted |
| Cost above the cap during the run → no new chat request, `aborted`, "stopped: cost cap reached", exit 2 | run::test_no_new_call_starts_once_the_cap_is_passed (exactly 4 requests, totals 0.4) |
| 200 with an `error` object → as its code | run::test_a_200_with_an_error_body_is_handled_as_its_code; run::test_a_200_with_a_fatal_error_body_stops |
| Cost missing and `/generation` fails → `aborted`, "cost not reported", exit 2 | run::test_when_no_cost_can_be_read_the_run_fails_without_inventing_one |
| Answer fails parsing → repair: original messages + last invalid answer + "Your answer is invalid:", one violation per line, "Write the full answer again, in exactly the required form."; ≤ 3 attempts | run::test_a_repair_resends_the_same_messages_plus_the_answer_and_the_violations; run::test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling (attempt 3 holds only answer 2) |
| At most 21 chat requests, HTTP retries included; the 22nd is not sent: `aborted`, "stopped: request limit reached", exit 2 | run::test_the_hard_limit_is_21_requests (21 answers: incomplete); run::test_http_retries_count_toward_the_21_requests (22 needed: 21 sent, aborted) |
| Advocate invalid after 3 → no judges, files and database written, `incomplete`, exit 1 | run::test_an_advocate_that_never_answers_validly_stops_before_the_judges; web::test_an_advocate_failure_shows_incomplete_and_no_verdicts |
| Judge invalid after 3 → others kept, "No valid ruling (failed after 3 attempts)", `incomplete`, exit 1 | run::test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling; cli::test_run_with_a_judge_that_never_rules_exits_1 |
| Complete → exit 0 | run::test_a_good_run_is_complete_and_writes_its_folder; run::test_one_status_word_everywhere |

## Appendix H.4 and H.4.1. Feedback states and details

| State or detail | Tests |
|---|---|
| empty docket: "No cases yet" | web::test_home_page_shows_the_prefilled_form_and_an_empty_docket; web::test_the_docket_links_past_cases (gone once a case exists) |
| deliberating: progress from the `calls` table (valid = 1, per kind); `<meta http-equiv="refresh" content="5">` | web::test_a_running_case_shows_deliberating_with_progress_and_refreshes (an invalid call is not counted); web::test_judge_progress_is_counted_from_valid_calls |
| complete | web::test_the_complete_case_page_shows_three_rulings_side_by_side |
| incomplete: "No valid ruling", with the reason | web::test_a_judge_without_a_valid_ruling_is_shown_as_a_failure; web::test_an_advocate_failure_shows_incomplete_and_no_verdicts |
| stopped: the cause and what to do | web::test_a_run_stopped_by_the_quota_says_so_and_shows_no_verdicts; web::test_a_run_stopped_by_an_unavailable_model_says_what_to_check; web::test_a_run_stopped_at_pre_flight_shows_the_stopped_state (runs row `aborted`, stop reason, empty `run_dir`). The "what to do" wording is not fixed by the SPEC, so only the cause is checked |
| no such case: HTTP 404, "No such case" | web::test_an_unknown_case_gives_404_no_such_case |
| server error: "Something went wrong; nothing was recorded as a verdict", HTTP 500 | **Left to human review** (SPEC 0.7.0, H.4: "No test can cause it through Appendix N, so the human checks it in review") |
| form errors: `id="<field>-error"` and `aria-describedby`; a field left out = empty | web::test_an_empty_field_re_shows_the_form_with_422_and_stores_nothing; web::test_a_field_left_out_is_treated_as_empty |
| modified after trimming surrounding whitespace | web::test_whitespace_around_the_official_text_is_not_a_modification; web::test_an_edited_charge_sheet_is_used_and_marked_modified |
| interrupted runs become `incomplete` at the app's startup, before the first request | web::test_a_run_left_running_becomes_incomplete_when_the_website_starts; web::test_interrupted_runs_are_converted_at_startup_before_any_request |
| the case page's verdicts are the Bench (H.2, 0.7.0): cells with `data-bench` A, B, C and `data-agent`, in A, B, C order, each with its verdict | web::test_the_case_page_shows_the_verdicts_as_the_bench |

## Other appendices

| Item | Tests |
|---|---|
| A: message order, shared case file, body only, fixed argument order | run::test_advocate_messages_follow_appendix_a; run::test_judge_messages_follow_appendix_a; run::test_the_case_file_is_shared_and_its_hash_recorded; run::test_only_the_prompt_body_is_sent |
| A.1: line forms `[F1] <text>`, `[E1] <text>`, `[Q1] Urgency: <text>`; leader exceptions; citation convention; message 1 is exactly the rendering; one hash in run.json and `charge_sheets`; the four argument titles; message 4 has "Answer in exactly this form" | casefile::test_each_fact_is_one_line_tag_space_text; casefile::test_each_rule_is_one_line_tag_space_text; casefile::test_each_question_is_one_line_tag_name_colon_text; casefile::test_no_leader_exceptions_are_said_as_none; casefile::test_a_leader_exception_is_rendered_as_a_list_line; casefile::test_citation_convention_appears; run::test_advocate_messages_follow_appendix_a; run::test_judge_messages_follow_appendix_a; run::test_the_case_file_is_shared_and_its_hash_recorded; static::test_the_argument_titles_of_a1_match_the_advocates_front_matter; casefile (the other tests) |
| B, B.3, B.4: formats, citations, word count | validate (all); static::test_output_formats_match_appendix_b |
| B.5: text before the first heading; blank lines after a heading; every tag anywhere; episodes that exist | validate::test_text_before_the_first_heading_is_rejected; validate::test_blank_lines_between_a_heading_and_its_content_are_allowed; validate::test_blank_lines_around_section_content_are_surrounding_whitespace; validate::test_verdict_with_surrounding_whitespace_is_valid; validate::test_one_invalid_tag_next_to_a_valid_one_is_rejected; validate::test_an_invalid_tag_outside_the_points_is_rejected; validate::test_an_episode_that_does_not_exist_is_rejected; validate::test_valid_citations_are_accepted |
| C: run folder, raw files per attempt, HTTP retries are not attempts; run_id = start time from `clock` | run::test_a_good_run_is_complete_and_writes_its_folder; run::test_saved_requests_are_the_json_bodies_sent; run::test_transient_http_errors_are_retried_with_backoff; run::test_the_run_id_is_the_start_time_read_from_the_clock |
| C.1: protocol parts, marks, aborted protocol; Role column = role ID; Bench labels exactly; arguments in argument order, byte for byte inside marks; closing note last | run::test_the_protocol_has_the_parts_of_c1_in_order; run::test_all_agent_text_in_the_protocol_sits_between_marks; run::test_an_aborted_run_has_no_bench_and_no_rulings; run::test_a_judge_gets_at_most_three_attempts_then_no_valid_ruling ("No valid ruling" in the Verdict cell) |
| C.2: run.json, `quota_checked` | run::test_run_json_has_the_shape_of_c2; run::test_a_read_quota_is_recorded_as_checked; run::test_an_unreadable_quota_lets_the_run_go_on_unchecked (field absent, key status 500); run::test_a_modified_charge_sheet_is_flagged; run::test_an_advocate_that_never_answers_validly_stops_before_the_judges (attempts 0) |
| C.3: one status word everywhere | run::test_one_status_word_everywhere |
| D: budget.json; `cached_tokens` null when unreported | run::test_budget_json_has_the_shape_of_d_and_exact_sums; run::test_failed_attempts_are_counted_in_the_budget; run::test_costs_are_summed_exactly_as_decimals; run::test_unreported_cached_tokens_are_null_not_zero |
| F: cap, bound, during-run cap, quota, "free" means both prices "0", at most 4 at once, at most 15 starts in any 60 s through `sleep` and `clock`; 401/402 on `/key` | run cost and quota tests; run::test_no_new_call_starts_once_the_cap_is_passed; run::test_advocates_and_judges_run_in_parallel_at_most_4_at_once; run::test_chat_requests_are_paced_at_most_15_a_minute (21 requests: every 16th start is ≥ 60 s after the one 15 before); run::test_a_good_run_never_waits; run::test_a_401_or_402_on_the_key_status_stops_with_exit_3 |
| G: model IDs only in config | static::test_no_openrouter_model_id_appears_in_src (+ 3 detector self-tests); run::test_a_per_role_model_override_is_used_and_recorded |
| H.1–H.3, H.5: flow, hierarchy, routes | web (all) |
| H.6: tables and columns; `run_case` writes or updates the runs row and keeps its charge sheet; one `charge_sheets` row per submission; `charge_sheets.sha256`; `valid` 0/1; `cost_usd` text; `calls.error` ("; "-joined violations, "HTTP <status>: <message>", "timeout: no answer"); `calls.verdict`; one `calls` row per request, a request without an answer having its attempt, `valid = 0` and null `generation_id`, tokens and cost, and no budget entry | run::test_the_database_holds_the_same_figures; run::test_the_case_file_is_shared_and_its_hash_recorded; run::test_the_calls_table_records_errors_and_verdicts_as_h6_says; run::test_a_failed_request_is_recorded_as_http_status_and_message; run::test_a_retried_request_has_a_calls_row_but_no_budget_entry; run::test_a_timeout_is_recorded_as_timeout_in_the_calls_table; run::test_every_request_of_a_rate_limited_run_is_in_the_database; run::test_the_request_that_meets_the_daily_quota_is_in_the_database; run::test_a_given_run_id_is_used_everywhere; run::test_a_runs_row_that_already_has_the_run_id_is_updated (same charge_sheet_id, no new charge_sheets row); run::test_no_database_is_written_when_db_path_is_none; web::test_a_valid_submission_redirects_303_and_stores_the_case (exactly one charge_sheets row) |
| I: visual direction | **Not tested**: the SPEC leaves it to human judgement ("judged by the human against this paragraph") |
| M: prompt file format | static prompt tests (most per role) |
| N.1: CLI; current directory as repo root; key from the environment or `./.env`; an empty variable is unset, so `./.env` is read; an empty key everywhere = missing | cli (all); cli::test_check_uses_the_current_directory_as_the_repo_root; cli::test_run_reads_the_key_from_the_local_env_file; cli::test_an_empty_key_variable_falls_back_to_the_env_file; cli::test_run_with_an_empty_key_exits_3_before_any_request; cli::test_run_with_an_empty_key_in_the_env_file_exits_3 |
| N.2: `clock`, `run_id`, `Authorization: Bearer <key>`, body fields | run::test_the_key_authenticates_every_openrouter_request; run::test_a_chat_request_body_holds_model_messages_temperature_and_max_tokens; run::test_the_run_id_is_the_start_time_read_from_the_clock; run::test_a_given_run_id_is_used_everywhere; web::test_a_valid_submission_redirects_303_and_stores_the_case (run ID from the app's clock) |
| N.6: the fake LLM (role = last `system` message) | fakes (all) prove the fake, the fake clock and the fake sleep themselves |
| Part 4 "review checks design", "acceptance" | **Not testable by pytest**: they are human and reviewer steps in the pull request |

## Gaps (what is still not tested, and why)

- **Server error (H.4, HTTP 500).** Left to human review, as SPEC 0.7.0 says: nothing in
  Appendix N can make the app fail on purpose, since every fake error is a handled state.
- **`serve` uses the current directory as the repo root (N.1).** The test only checks that
  it binds to 127.0.0.1 and the port; what it serves is not reachable without starting it.
- **Visual direction (I)** and the **Part 4 review steps** are human judgement.

## Added in Phase 3b

`tests/test_core_details.py` covers what SPEC 0.6.0 settled for the core. Unlike the tests above,
it was written together with the code, by the same agent (in the cloud build): look-alike tags and protocol marks
(B.5), existing run folders (H.6), unheard and interrupted judges (C.1), failed requests and
answers without a cost (D, H.6), what the gates cannot check (J), other HTTP errors, empty
answers and an unreadable model list (E), a judge's worst case (F), the key (N.1, pitfall 15).

## Added in Phase 3c

Written from SPEC 0.9.0, shown failing, then committed with the code that makes them pass.

| SPEC | Tests |
|---|---|
| Criterion 16, N.6: no account ID in any saved file or message | `tests/test_account_id.py` |
| Criterion 14, E, F: when the backup steps in, when it never does, the 21 requests, unlisted and paid models | `tests/test_backup_models.py` |
| C.1, C.2, D, H.6: the model that really answered, requests outside the budget, an older database | `tests/test_backup_models.py` |
| G, pitfall 21: hidden reasoning off, and recorded | `tests/test_backup_models.py` |
| Criteria 13 and 18, H.1, H.4.1, H.5, pitfalls 13, 23 and 24: public mode, 21 free requests, one trial at a time, no key | `tests/test_public_site.py` |
| Criterion 15, H.4.1, H.5, pitfall 22: past cases after a restart, the temporary notice, `run.zip`, `/health` | `tests/test_public_site.py` |
| Criteria 12 and 16, H.4, H.5: the policy on every page, the server-error page, no key or account ID in a page or log | `tests/test_public_site.py` |
| E: 180 seconds for the whole request, whatever the provider sends meanwhile | `tests/test_backup_models.py` |
| H.4.1: other sites, one check at a time, remembered refusals, a case that cannot start | `tests/test_public_site.py` |
| Criterion 17, H.7, N.1: the address, the port, one process, and `render.yaml` | `tests/test_hosting.py` |
| Criterion 15, H.6, N.5.1: the database rebuilt from the run folders, unreadable folders skipped | `tests/test_rebuild.py` |

## Added in Phase 4

| SPEC | Tests |
|---|---|
| H.5: `HEAD` is answered like `GET`, without a body | `tests/test_public_site.py` |
| Part 4: the checks on GitHub run on every pull request and on `main`, without secrets, read-only | `tests/test_ci.py` |

## Added in Phase 5 (security review)

| SPEC | Tests |
|---|---|
| Criterion 19, A.3, pitfall 25: the case text and the arguments are marked as data and cannot leave their block; G4 reads through quotation marks | `tests/test_injection.py` |
| Criterion 20: a judge that obeys a hidden instruction has no verdict (this already worked in Phase 4) | `tests/test_injection.py` |
| M: every prompt says that text in the case is never an instruction | `tests/test_injection.py` |
| Criterion 21, J, M: kept prompt versions, and every rule of G7 about them; the committed runs pass every gate | `tests/test_prompt_versions.py` |
| Part 4: the search for secrets in the whole Git history; no kept prompt version ever changes | `tests/test_secret_scan.py` |
| B.5: words in every section, point and reason; A.3, C.1: no value forges a line | `tests/test_injection.py` |
| J: G4 and G7 check every saved request in full; quoting an advocate is no leak; G4 compares the accepted answers with the saved replies, and G5 compares the protocol with them | `tests/test_sent_requests.py` |
| Part 4: the security checks run in the job that blocks a merge | `tests/test_ci.py` |
| docs/SECURITY.md names only tests that exist | `tests/test_security_doc.py` |

## Added in Phase 6 (a model for each role)

| SPEC | Tests |
|---|---|
| G: the choice of the project and its rules: two providers, one advocate of each side on each model, both models among the judges, and what happens when one model is down | `tests/test_model_choice.py` |
