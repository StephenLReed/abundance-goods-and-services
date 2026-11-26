"""Synthetic record and original-reader fixtures for section-native review."""

from csv import DictWriter
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path


@dataclass(frozen=True)
class Section:
    stable_id: str
    label: str
    body: str
    status: str = "active"


@dataclass(frozen=True)
class Version:
    document_id: str
    version_id: str
    sections: tuple[Section, ...]


@dataclass(frozen=True)
class Address:
    document_id: str
    version_id: str
    section_id: str
    section_digest: str


ROOT=Path(__file__).resolve().parent
DELIVERY=Section("clause-delivery","4","Deliver within 21 days of confirmation.")
PRICE=Section("clause-price","7","Total consideration is USD 2,400.")
REMEDY=Section("clause-remedy","9","Send written notice within 30 days.")
ORIGINAL=Version("example-agreement","v1",(DELIVERY,PRICE,REMEDY))
AMENDED=Version("example-agreement","v2",(
    replace(PRICE,label="2"), replace(DELIVERY,label="3",body="Deliver within 28 days of confirmation."),
    replace(REMEDY,label="5",status="retired"),
))
OTHER=Version("unrelated-agreement","v1",ORIGINAL.sections)


def fixture_digest(payload):
    # Fixture encoding only. Real independently implemented systems need a canonicalization profile.
    data=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")
    return sha256(data).hexdigest()


def section_digest(section):
    return fixture_digest({"stable_id":section.stable_id,"body":section.body,"status":section.status})


def manifest(version):
    return {
        "document":version.document_id, "version":version.version_id,
        "sections":[{"stable_id":s.stable_id,"label":s.label,"digest":section_digest(s)} for s in version.sections],
    }


def address(version, section):
    return Address(version.document_id,version.version_id,section.stable_id,section_digest(section))


def resolve(ref, candidate, archive):
    """Classify a lookup without converting an old approval into current authority."""
    if candidate.document_id!=ref.document_id:
        return "wrong_document",False,False
    matches=[s for s in candidate.sections if s.stable_id==ref.section_id]
    if not matches:
        return "unresolved",False,False
    if len(matches)!=1:
        return "ambiguous_section",False,False
    section=matches[0]
    if candidate.version_id==ref.version_id:
        if section_digest(section)==ref.section_digest and section.status=="active":
            return "original_version",True,True
        return "original_identity_conflict",False,False

    has_verified_original=any(
        v.document_id==ref.document_id and v.version_id==ref.version_id
        and any(s.stable_id==ref.section_id and section_digest(s)==ref.section_digest for s in v.sections)
        for v in archive
    )
    if not has_verified_original:
        return "missing_original",False,False
    if section.status=="retired":
        return "retired_with_original_available",True,False
    if section_digest(section)!=ref.section_digest:
        return "changed_show_comparison",True,False
    return "unchanged_show_current_with_original",True,False


@dataclass(frozen=True)
class Evidence:
    actual_view: str = "screen"
    primary_address: str = "stable_semantic_id"
    version_matches: bool = True
    scope_allowed_at_view: bool = True
    operative_copy_independently_verifies: bool = True
    accessible_navigation: bool = True
    unit_in_scope: bool = True
    reviewer_observed: bool = True
    projection_independently_observed: bool = False
    later_mode: str = ""


def classify(evidence):
    if not evidence.unit_in_scope:
        return "outside_substantive_frame",False,False,False
    if not evidence.reviewer_observed:
        return "unresolved_original_review",False,False,False
    if not evidence.scope_allowed_at_view:
        return "unauthorized_original_review",False,False,False
    digital=evidence.actual_view in {"screen","projected","assistive_renderer"}
    native=digital and all((
        evidence.primary_address=="stable_semantic_id",evidence.version_matches,
        evidence.operative_copy_independently_verifies,evidence.accessible_navigation,
    ))
    projected=native and evidence.actual_view=="projected" and evidence.projection_independently_observed
    label="section_native" if native else "other_digital" if digital else "paper"
    return label,digital,native,projected


def address_fixtures():
    damaged=replace(ORIGINAL,sections=(replace(DELIVERY,body="Deliver within 49 days of confirmation."),PRICE,REMEDY))
    cases=(
        ("original_delivery_reference",DELIVERY,ORIGINAL,(ORIGINAL,)),
        ("unchanged_content_renumbered",PRICE,AMENDED,(ORIGINAL,)),
        ("changed_delivery_operative_text",DELIVERY,AMENDED,(ORIGINAL,)),
        ("retired_remedy",REMEDY,AMENDED,(ORIGINAL,)),
        ("same_anchor_other_agreement",DELIVERY,OTHER,(ORIGINAL,)),
        ("unavailable_original_contract",DELIVERY,AMENDED,()),
        ("altered_text_claims_original_version",DELIVERY,damaged,(ORIGINAL,)),
        ("renderer_has_no_original_section",DELIVERY,replace(AMENDED,sections=(PRICE,REMEDY)),(ORIGINAL,)),
        ("duplicate_stable_id_in_candidate",DELIVERY,replace(AMENDED,sections=(DELIVERY,PRICE,DELIVERY)),(ORIGINAL,)),
    )
    for name,section,candidate,archive in cases:
        key=address(ORIGINAL,section)
        state,verified,version_authority=resolve(key,candidate,archive)
        yield {"fixture":name,"original_version":key.version_id,"original_section_id":key.section_id,
               "candidate_version":candidate.version_id,"lookup_result":state,"original_reference_recoverable":verified,
               "exact_original_version_and_clause_verified":version_authority}


def archive_fixtures():
    expected=manifest(ORIGINAL)
    # The issuer and archive approvals below are preregistered evidence inputs, as are their failures.
    # Authenticity, assent, time validation and signature verification belong to the production verifier.
    authorized_manifest_digest=fixture_digest(expected)
    alternate_render=fixture_digest({"version":"v1","format":"fixed export","without_page_authority":True})
    cases=(
        ("approved_exact_archive",ORIGINAL,authorized_manifest_digest,alternate_render,True,True),
        ("modified_operative_version",AMENDED,authorized_manifest_digest,alternate_render,True,True),
        ("unsigned_digest_replaced",AMENDED,fixture_digest(manifest(AMENDED)),alternate_render,False,True),
        ("trusted_authorization_missing",ORIGINAL,authorized_manifest_digest,alternate_render,False,True),
        ("importer_has_no_permitted_archive_access",ORIGINAL,authorized_manifest_digest,alternate_render,True,False),
        ("disputed_or_changed_rendering",ORIGINAL,authorized_manifest_digest,fixture_digest("changed"),True,True),
    )
    for name,version,authenticated_digest,render,approval,archive_access in cases:
        matches_manifest=fixture_digest(manifest(version))==authenticated_digest
        matches_presentation=render==alternate_render
        yield {"fixture":name,"preserved_content_manifest_matches":matches_manifest,
               "retained_fixed_export_digest_matches":matches_presentation,"independently_authenticated_approval_fixture":approval,
               "archival_access_verified":archive_access,"independent_operative_copy_verifies_in_fixture":
               matches_manifest and matches_presentation and approval and archive_access}


def review_fixtures():
    native=Evidence()
    cases={
        "screen_reflow":native,
        "dynamic_pages_semantic_addresses":native,
        "keyboard_and_screen_reader_sections":replace(native,actual_view="assistive_renderer"),
        "paper_only":replace(native,actual_view="paper",primary_address="page"),
        "digitally_signed_read_on_paper":replace(native,actual_view="paper",primary_address="page",later_mode="electronic_signature"),
        "scanned_pdf_with_onscreen_outline":replace(native,primary_address="fixed_page_with_outline"),
        "screen_of_fixed_raster_pages":replace(native,primary_address="page"),
        "official_fixed_export_only":replace(native,primary_address="page"),
        "reflow_wrong_operative_version":replace(native,version_matches=False),
        "private_display_scope_absent":replace(native,scope_allowed_at_view=False),
        "native_export_cannot_be_independently_verified":replace(native,operative_copy_independently_verifies=False),
        "scroll_only_without_accessible_section_navigation":replace(native,accessible_navigation=False),
        "projected_same_version_independently_confirmed":replace(native,actual_view="projected",projection_independently_observed=True),
        "projected_telemetry_only":replace(native,actual_view="projected"),
        "projector_observed_wrong_version":replace(native,actual_view="projected",projection_independently_observed=True,version_matches=False),
        "projection_after_first_review":replace(native,actual_view="paper",primary_address="page",later_mode="projected"),
        "reviewer_declines_evidence":replace(native,reviewer_observed=False),
        "non_substantive_delivery_side_effect":replace(native,unit_in_scope=False),
        "native_version_missing_stable_address":replace(native,primary_address="uncommitted_ai_excerpt"),
    }
    for name,evidence in cases.items():
        label,digital,strict,projection=classify(evidence)
        yield {"fixture":name,**vars(evidence),"mode":label,"qualifying_any_digital":digital,
               "qualifying_section_native":strict,"qualifying_verified_projection":projection}


def write_rows(path,rows):
    records=list(rows)
    with path.open("w",encoding="utf-8",newline="") as file:
        writer=DictWriter(file,fieldnames=records[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def main():
    out=ROOT/"projections"
    out.mkdir(exist_ok=True)
    write_rows(out/"section_reference_replay.csv",address_fixtures())
    write_rows(out/"archive_verification_replay.csv",archive_fixtures())
    write_rows(out/"reader_mode_replay.csv",review_fixtures())


if __name__=="__main__":
    main()
