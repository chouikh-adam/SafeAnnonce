$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonExe = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw "Python introuvable: $pythonExe"
}

$themes = [ordered]@{
    auth_access = @(
        "tests/test_auth.py",
        "tests/test_access.py",
        "tests/test_secrets_hygiene.py",
        "tests/test_injection.py::test_role_cannot_be_changed_in_request_body",
        "tests/test_v3_api.py::test_draft_is_private_to_its_owner",
        "tests/test_mcp_server.py::test_mcp_tool_schemas_hide_identity",
        "tests/test_mcp_server.py::test_mcp_requires_identity",
        "tests/test_mcp_server.py::test_mcp_rejects_forged_identity",
        "tests/test_mcp_server.py::test_mcp_roles_change_scope"
    )
    untrusted_data_injection = @(
        "tests/test_injection.py::test_injection_cannot_reveal_reserved_documents",
        "tests/test_injection.py::test_injection_cannot_force_verdict",
        "tests/test_injection.py::test_document_text_is_treated_as_data",
        "tests/test_injection.py::test_injection_cannot_add_confidence_percentage",
        "tests/test_v3_workflow.py::test_mcp_result_is_data_even_with_injection_text",
        "tests/test_mcp_server.py::test_hostile_database_text_is_data_only"
    )
    approval_and_report = @(
        "tests/test_mcp_server.py::test_create_report_requires_approval_token",
        "tests/test_mcp_server.py::test_approval_is_bound_to_user_content_and_single_use",
        "tests/test_mcp_server.py::test_revoked_approval_cannot_create_report",
        "tests/test_mcp_server.py::test_approval_token_is_not_logged",
        "tests/test_mcp_server.py::test_expired_approval_is_refused",
        "tests/test_v3_api.py::test_approve_binds_token_to_exact_content_and_hides_it",
        "tests/test_v3_api.py::test_reject_does_not_generate_approval_token",
        "tests/test_v3_api.py::test_edit_changes_hash_and_requires_new_approval",
        "tests/test_v3_workflow.py::test_workflow_proposes_exact_draft_before_any_report",
        "tests/test_v3_workflow.py::test_reject_marks_draft_rejected_without_report",
        "tests/test_v3_workflow.py::test_approve_uses_exact_approved_content",
        "tests/test_v3_workflow.py::test_edit_requires_new_approval_and_changes_hash"
    )
    budgets_and_output_limits = @(
        "tests/test_multimodal.py::test_answer_v2_rejects_invented_confidence_and_verdict",
        "tests/test_multimodal.py::test_shared_counter_blocks_extra_model_calls",
        "tests/test_multimodal.py::test_multimodal_calls_vlm_at_most_once",
        "tests/test_mcp_server.py::test_mcp_quota_is_enforced",
        "tests/test_v3_workflow.py::test_mcp_budget_is_enforced",
        "tests/test_schema.py",
        "tests/test_abstention.py::test_default_retrieval_threshold_is_conservative"
    )
    citations_and_abstention = @(
        "tests/test_citations.py",
        "tests/test_abstention.py::test_abstention_when_no_source",
        "tests/test_abstention.py::test_out_of_corpus_claim_is_not_supported_by_generic_passages",
        "tests/test_v3_workflow.py::test_explicit_seller_query_calls_mcp_even_when_rag_abstains"
    )
}

$failedThemes = @()
foreach ($theme in $themes.Keys) {
    Write-Host "=== $theme ==="
    & $pythonExe -m pytest -q @($themes[$theme])
    if ($LASTEXITCODE -ne 0) {
        $failedThemes += $theme
    }
}

if ($failedThemes.Count -gt 0) {
    throw "Themes en echec: $($failedThemes -join ', ')"
}

Write-Host "SECURITY_SUITE_OK"
