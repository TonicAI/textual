import pytest
import uuid

from tests.utils.generator_metadata_utils import (
    assert_has_every_kind_of_generator_metadata,
    every_kind_of_generator_metadata,
)
from tonic_textual.classes.generator_metadata.age_shift_metadata import AgeShiftMetadata
from tonic_textual.classes.generator_metadata.email_generator_metadata import EmailGeneratorMetadata
from tonic_textual.classes.generator_metadata.person_age_generator_metadata import PersonAgeGeneratorMetadata
from tonic_textual.classes.enums.file_redaction_policies import docx_comment_policy, docx_image_policy, docx_table_policy, pdf_signature_policy, pdf_synth_mode_policy
from tonic_textual.classes.tonic_exception import DatasetNameAlreadyExists
from tonic_textual.enums.pii_state import PiiState
from tonic_textual.enums.pii_type import PiiType


def test_edit_dataset(textual, created_datasets):
    # name must be unique. if you already have a dataset, fetch it using get_dataset()
    name1 = str(uuid.uuid4())
    name2 = str(uuid.uuid4())
    dataset = textual.create_dataset(name1)
    # Register both names: the dataset is renamed below, and per-name delete
    # failures are tolerated, so registering both covers success and failure paths.
    created_datasets.append(name1)
    created_datasets.append(name2)

    dataset.edit(name=name2, label_allow_lists={"ORGANIZATION": ["that"]})
    assert 'ORGANIZATION' in dataset.label_allow_lists
    assert len(dataset.label_allow_lists) == 1
    assert isinstance(dataset.label_allow_lists['ORGANIZATION'], list)

    assert dataset.name == name2


def test_edit_dataset_with_copied_metadata_and_config(textual, created_datasets):
    name1 = str(uuid.uuid4())
    name2 = str(uuid.uuid4())

    dataset1 = textual.create_dataset(name1)
    created_datasets.append(name1)
    dataset2 = textual.create_dataset(name2)
    created_datasets.append(name2)

    outbound_person_age_metadata = PersonAgeGeneratorMetadata(
        scramble_unrecognized_dates=False,
        metadata=AgeShiftMetadata(age_shift_in_years=10)
    )

    dataset1.edit(
        generator_config={PiiType.LOCATION_COMPLETE_ADDRESS.name:PiiState.Redaction},
        generator_metadata={PiiType.PERSON_AGE:outbound_person_age_metadata}
    )

    dataset2.edit(
        generator_config=dataset1.generator_config,
        generator_metadata=dataset1.generator_metadata
    )

    assert dataset2.generator_config[PiiType.LOCATION_COMPLETE_ADDRESS.name] == PiiState.Redaction
    assert dataset2.generator_metadata[PiiType.PERSON_AGE.name].metadata.age_shift_in_years == 10


def test_edits_without_generator_metadata_keep_it(textual, created_datasets):
    name = str(uuid.uuid4())
    new_name = str(uuid.uuid4())
    created_datasets.extend([name, new_name])
    dataset = textual.create_dataset(name)
    dataset.edit(generator_metadata=every_kind_of_generator_metadata())

    for edit_args in [
        {"name": new_name},
        {
            "label_block_lists": {"NAME_GIVEN": ["Block.*"]},
            "label_allow_lists": {"ORGANIZATION": ["Allow.*"]},
        },
        {"generator_config": {PiiType.NAME_GIVEN.name: PiiState.Synthesis}},
        {"docx_image_policy_name": docx_image_policy.ignore},
    ]:
        dataset.edit(**edit_args)
        assert_has_every_kind_of_generator_metadata(textual.get_dataset(new_name))


def test_edits_without_generator_config_keep_it(textual, created_datasets):
    name = str(uuid.uuid4())
    new_name = str(uuid.uuid4())
    created_datasets.extend([name, new_name])
    dataset = textual.create_dataset(name)
    dataset.edit(generator_config={PiiType.NAME_GIVEN.name: PiiState.Synthesis})

    dataset.edit(name=new_name)

    dataset = textual.get_dataset(new_name)
    assert dataset.generator_config[PiiType.NAME_GIVEN.name] == PiiState.Synthesis


def test_provided_generator_metadata_replaces_all_of_it(textual, created_datasets):
    name = str(uuid.uuid4())
    created_datasets.append(name)
    dataset = textual.create_dataset(name)
    default_age_shift = dataset.generator_metadata["PERSON_AGE"].metadata.age_shift_in_years
    assert default_age_shift != 10
    dataset.edit(generator_metadata=every_kind_of_generator_metadata())

    dataset.edit(
        generator_metadata={PiiType.EMAIL_ADDRESS: EmailGeneratorMetadata(preserve_domain=True)}
    )

    metadata = textual.get_dataset(name).generator_metadata
    assert metadata["EMAIL_ADDRESS"].preserve_domain is True
    assert metadata["PERSON_AGE"].metadata.age_shift_in_years == default_age_shift

    dataset.edit(generator_metadata={})

    metadata = textual.get_dataset(name).generator_metadata
    assert metadata["EMAIL_ADDRESS"].preserve_domain is False


def test_copy_from_dataset(textual, created_datasets):
    source_name = str(uuid.uuid4())
    target_name = str(uuid.uuid4())
    source = textual.create_dataset(source_name)
    created_datasets.append(source_name)
    target = textual.create_dataset(target_name)
    created_datasets.append(target_name)
    source.edit(
        generator_config={PiiType.NAME_GIVEN.name: PiiState.Synthesis},
        generator_metadata=every_kind_of_generator_metadata(),
        label_block_lists={"NAME_GIVEN": ["Block.*"]},
        label_allow_lists={"ORGANIZATION": ["Allow.*"]},
        docx_image_policy_name=docx_image_policy.ignore,
        docx_comment_policy_name=docx_comment_policy.ignore,
        docx_table_policy_name=docx_table_policy.remove,
        pdf_signature_policy_name=pdf_signature_policy.ignore,
        pdf_synth_mode_policy_name=pdf_synth_mode_policy.V2,
    )

    target.edit(copy_from_dataset=textual.get_dataset(source_name))

    target = textual.get_dataset(target_name)
    assert target.name == target_name
    assert target.generator_config[PiiType.NAME_GIVEN.name] == PiiState.Synthesis
    assert_has_every_kind_of_generator_metadata(target)
    assert target.label_block_lists == {"NAME_GIVEN": ["Block.*"]}
    assert target.label_allow_lists == {"ORGANIZATION": ["Allow.*"]}
    assert target.docx_image_policy == docx_image_policy.ignore
    assert target.docx_comment_policy == docx_comment_policy.ignore
    assert target.docx_table_policy == docx_table_policy.remove
    assert target.pdf_signature_policy == pdf_signature_policy.ignore
    assert target.pdf_synth_mode_policy == pdf_synth_mode_policy.V2


def test_copy_from_dataset_without_settings_clears_them(textual, created_datasets):
    source_name = str(uuid.uuid4())
    target_name = str(uuid.uuid4())
    created_datasets.extend([source_name, target_name])
    source = textual.create_dataset(source_name)
    target = textual.create_dataset(target_name)
    target.edit(
        generator_metadata=every_kind_of_generator_metadata(),
        label_block_lists={"NAME_GIVEN": ["Block.*"]},
        label_allow_lists={"ORGANIZATION": ["Allow.*"]},
    )

    target.edit(copy_from_dataset=source)

    target = textual.get_dataset(target_name)
    assert target.generator_metadata == source.generator_metadata
    assert target.label_block_lists == {}
    assert target.label_allow_lists == {}


def test_edit_datasetname_to_conflict(textual, created_datasets):
    # name must be unique. if you already have a dataset, fetch it using get_dataset()
    name1 = str(uuid.uuid4())
    name2 = str(uuid.uuid4())
    textual.create_dataset(name1)
    created_datasets.append(name1)
    dataset2 = textual.create_dataset(name2)
    created_datasets.append(name2)

    with pytest.raises(DatasetNameAlreadyExists):
        dataset2.edit(name=name1)

def test_policies(textual, created_datasets):

    name = 'policy-edit-'+str(uuid.uuid4())
    ds = textual.create_dataset(name)
    created_datasets.append(name)

    assert ds.docx_image_policy==docx_image_policy.redact
    assert ds.docx_comment_policy==docx_comment_policy.remove
    assert ds.docx_table_policy==docx_table_policy.redact
    assert ds.pdf_signature_policy==pdf_signature_policy.redact
    assert ds.pdf_synth_mode_policy==pdf_synth_mode_policy.V5

    ds.edit(
        pdf_synth_mode_policy_name=pdf_synth_mode_policy.V2,
        docx_comment_policy_name=docx_comment_policy.ignore,
        docx_image_policy_name=docx_image_policy.ignore,
        docx_table_policy_name=docx_table_policy.remove,
        pdf_signature_policy_name=pdf_signature_policy.ignore)

    assert ds.docx_image_policy==docx_image_policy.ignore
    assert ds.docx_comment_policy==docx_comment_policy.ignore
    assert ds.docx_table_policy==docx_table_policy.remove
    assert ds.pdf_signature_policy==pdf_signature_policy.ignore
    assert ds.pdf_synth_mode_policy==pdf_synth_mode_policy.V2

    ds = textual.get_dataset(name)

    assert ds.docx_image_policy==docx_image_policy.ignore
    assert ds.docx_comment_policy==docx_comment_policy.ignore
    assert ds.docx_table_policy==docx_table_policy.remove
    assert ds.pdf_signature_policy==pdf_signature_policy.ignore
    assert ds.pdf_synth_mode_policy==pdf_synth_mode_policy.V2