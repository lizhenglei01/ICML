# Offline DAG v2 acceptance report

{
  "same_topic_different_goals": {
    "edge_hashes_differ": true,
    "partition_hashes_differ": true,
    "goal_reverse_trace": true,
    "passed": true
  },
  "frozen_unseen_topic": {
    "generator_sha256": "a4ce7098a5434a808d2b2d773b309ae58836721cd768910521348bd1eaf65d08",
    "topic_grep_hits_in_generator_dictionary": [],
    "formula_count": 792,
    "cross_sheet_ratio": 0.3939393939393939,
    "sheet_count": 5,
    "healthy_lo_errors": [],
    "passed": true
  },
  "manifest_injection_mechanisms": {
    "formula_identity": {
      "driver": "orbital_debr_1!B5",
      "baseline_gold": -34,
      "perturbed_input": 117,
      "variants": {
        "plain_number": {
          "gold_value_after_upstream_xml_perturbation": 3,
          "bad_value": -34,
          "gold_changed": true,
          "bad_static": true,
          "precisely_intercepted": true,
          "lo_errors": [],
          "passed": true
        },
        "const_formula": {
          "gold_value_after_upstream_xml_perturbation": 3,
          "bad_value": -34,
          "gold_changed": true,
          "bad_static": true,
          "precisely_intercepted": true,
          "lo_errors": [],
          "passed": true
        },
        "zero_trick": {
          "gold_value_after_upstream_xml_perturbation": 3,
          "bad_value": -34,
          "gold_changed": true,
          "bad_static": true,
          "precisely_intercepted": true,
          "lo_errors": [],
          "passed": true
        }
      },
      "passed": true
    },
    "partial_hardcode": {
      "driver": "orbital_debr_1!B5",
      "gold_value_after_upstream_xml_perturbation": 3,
      "locally_hardcoded_value": -34,
      "gold_changed": true,
      "broken_did_not_follow_parameter": true,
      "precisely_intercepted": true,
      "lo_errors": [],
      "passed": true
    },
    "dormant_branch": {
      "driver": "orbital_debr_1!B5",
      "policy_metric": "orbital_debr_1!B8",
      "public_threshold": 4966.0,
      "baseline_static_value": -34,
      "gold_baseline_value": -34,
      "gold_flipped_value": 19932,
      "dormant_broken_flipped_value": -34,
      "baseline_matches_static": true,
      "gold_branch_flipped": true,
      "broken_branch_dormant": true,
      "difference": 19966,
      "precisely_intercepted": true,
      "lo_errors": [],
      "passed": true
    }
  },
  "ablation_template_vs_heterogeneous": {
    "heterogeneous_unique_r1c1": 30,
    "template_unique_r1c1": 18,
    "jaccard": 0.02127659574468085,
    "template_formula_count": 792,
    "template_healthy_lo_errors": [],
    "passed": true
  },
  "overall_passed": true,
  "scope_note": "Mechanism checks patch upstream numeric cell values inside OOXML packages, independently recalculate each scenario with LibreOffice, and compare gold against deliberately broken formula variants."
}
