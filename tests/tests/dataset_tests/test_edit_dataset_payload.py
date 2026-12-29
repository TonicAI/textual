import pytest

from tests.utils.generator_metadata_utils import every_kind_of_generator_metadata
from tonic_textual.classes.dataset import Dataset
from tonic_textual.classes.enums.file_redaction_policies import (
    docx_comment_policy,
    docx_image_policy,
    docx_table_policy,
    pdf_signature_policy,
    pdf_synth_mode_policy,
)
from tonic_textual.classes.generator_metadata.age_shift_metadata import AgeShiftMetadata
from tonic_textual.classes.generator_metadata.person_age_generator_metadata import (
    PersonAgeGeneratorMetadata,
)
from tonic_textual.classes.tonic_exception import BadArgumentsException
from tonic_textual.enums.pii_state import PiiState
from tonic_textual.enums.pii_type import PiiType


AGE_METADATA = {
    PiiType.PERSON_AGE: PersonAgeGeneratorMetadata(
        scramble_unrecognized_dates=False,
        metadata=AgeShiftMetadata(age_shift_in_years=10),
    )
}


class RequestCaptured(Exception):
    pass


class RecordingHttpClient:
    def __init__(self):
        self.request_data = None

    def http_put(self, _path, data):
        self.request_data = data
        raise RequestCaptured


def make_dataset(client, generator_metadata):
    return Dataset(
        client,
        "dataset-id",
        "dataset",
        [],
        [],
        generator_config={},
        generator_metadata=generator_metadata,
        label_block_lists={},
        label_allow_lists={},
    )


def get_edit_request(**edit_args):
    client = RecordingHttpClient()
    with pytest.raises(RequestCaptured):
        make_dataset(client, AGE_METADATA).edit(**edit_args)
    return client.request_data


# The API can replace stored settings with whatever is sent, and keeps them when nothing is sent.
def test_edit_sends_only_the_settings_it_was_given():
    assert get_edit_request(name="renamed") == {"id": "dataset-id", "name": "renamed"}


def test_edit_with_only_label_lists_does_not_send_generator_settings():
    request = get_edit_request(
        label_block_lists={"NAME_GIVEN": ["Block.*"]},
        label_allow_lists={"ORGANIZATION": ["Allow.*"]},
    )

    assert request == {
        "id": "dataset-id",
        "name": "dataset",
        "labelBlockLists": {"NAME_GIVEN": {"regexes": ["Block.*"]}},
        "labelAllowLists": {"ORGANIZATION": {"regexes": ["Allow.*"]}},
    }


@pytest.mark.parametrize(
    "edit_args, expected_settings",
    [
        ({"generator_config": {"NAME_GIVEN": PiiState.Synthesis}}, {"generatorSetup": {"NAME_GIVEN": "Synthesis"}}),
        ({"generator_metadata": {}}, {"generatorMetadata": {}}),
        ({"label_block_lists": {}}, {"labelBlockLists": {}}),
        ({"label_allow_lists": {}}, {"labelAllowLists": {}}),
        ({"docx_image_policy_name": docx_image_policy.ignore}, {"docXImagePolicy": "ignore"}),
        ({"docx_comment_policy_name": docx_comment_policy.ignore}, {"docXCommentPolicy": "ignore"}),
        ({"docx_table_policy_name": docx_table_policy.remove}, {"docXTablePolicy": "remove"}),
        ({"pdf_signature_policy_name": pdf_signature_policy.ignore}, {"pdfSignaturePolicy": "ignore"}),
        ({"pdf_synth_mode_policy_name": pdf_synth_mode_policy.V5}, {"pdfSynthModePolicy": "V5"}),
        ({"removed_generator_config_keys": ["MODEL:LABEL"]}, {"removedGeneratorSetupKeys": ["MODEL:LABEL"]}),
    ],
    ids=lambda value: next(iter(value)),
)
def test_editing_one_setting_sends_no_other_setting(edit_args, expected_settings):
    assert get_edit_request(**edit_args) == {
        "id": "dataset-id",
        "name": "dataset",
        **expected_settings,
    }


def test_edit_with_generator_metadata_sends_it():
    request = get_edit_request(generator_metadata=AGE_METADATA)

    assert request["generatorMetadata"] == {
        PiiType.PERSON_AGE: AGE_METADATA[PiiType.PERSON_AGE].to_payload()
    }


@pytest.mark.parametrize("source_metadata", [None, {}])
def test_copying_a_dataset_without_generator_metadata_clears_it(source_metadata):
    source = make_dataset(RecordingHttpClient(), source_metadata)

    assert get_edit_request(copy_from_dataset=source)["generatorMetadata"] == {}


def test_copying_a_dataset_loaded_from_the_api_copies_its_settings():
    # The API returns policies as strings and wraps each label's regexes in an object.
    label_block_lists = {"NAME_GIVEN": {"regexes": ["Block.*"]}}
    label_allow_lists = {"ORGANIZATION": {"regexes": ["Allow.*"]}}
    source = Dataset(
        RecordingHttpClient(),
        "source-id",
        "source",
        [],
        [],
        generator_config={"NAME_GIVEN": PiiState.Synthesis},
        generator_metadata=AGE_METADATA,
        label_block_lists=label_block_lists,
        label_allow_lists=label_allow_lists,
        docx_image_policy_name="Ignore",
        docx_comment_policy_name="Ignore",
        docx_table_policy_name="Remove",
        pdf_signature_policy_name="Ignore",
        pdf_synth_mode_policy="V5",
    )

    assert get_edit_request(copy_from_dataset=source) == {
        "id": "dataset-id",
        "name": "dataset",
        "generatorSetup": {"NAME_GIVEN": "Synthesis"},
        "generatorMetadata": {
            PiiType.PERSON_AGE: AGE_METADATA[PiiType.PERSON_AGE].to_payload()
        },
        "labelBlockLists": label_block_lists,
        "labelAllowLists": label_allow_lists,
        "docXImagePolicy": "Ignore",
        "docXCommentPolicy": "Ignore",
        "docXTablePolicy": "Remove",
        "pdfSignaturePolicy": "Ignore",
        "pdfSynthModePolicy": "V5",
    }


def test_copying_sends_every_kind_of_generator_metadata():
    metadata = every_kind_of_generator_metadata()
    source = make_dataset(RecordingHttpClient(), metadata)

    assert get_edit_request(copy_from_dataset=source)["generatorMetadata"] == {
        pii_type: value.to_payload() for pii_type, value in metadata.items()
    }


def test_copying_a_dataset_without_settings_clears_them():
    source = make_dataset(RecordingHttpClient(), None)
    source.generator_config = None

    request = get_edit_request(copy_from_dataset=source)

    assert request["generatorSetup"] == {}
    assert request["labelBlockLists"] == {}
    assert request["labelAllowLists"] == {}


def test_copying_can_also_rename():
    source = make_dataset(RecordingHttpClient(), AGE_METADATA)

    request = get_edit_request(name="renamed", copy_from_dataset=source)

    assert request["name"] == "renamed"
    assert PiiType.PERSON_AGE in request["generatorMetadata"]


def test_edit_sends_policy_enum_names():
    request = get_edit_request(
        docx_image_policy_name=docx_image_policy.ignore,
        docx_comment_policy_name=docx_comment_policy.ignore,
        docx_table_policy_name=docx_table_policy.remove,
        pdf_signature_policy_name=pdf_signature_policy.ignore,
        pdf_synth_mode_policy_name=pdf_synth_mode_policy.V5,
    )

    # An enum member equals its value ("Ignore"), so these also check that the name is sent.
    assert request["docXImagePolicy"] == "ignore"
    assert request["docXCommentPolicy"] == "ignore"
    assert request["docXTablePolicy"] == "remove"
    assert request["pdfSignaturePolicy"] == "ignore"
    assert request["pdfSynthModePolicy"] == "V5"


@pytest.mark.parametrize(
    "edit_args",
    [
        {"generator_config": {}},
        {"generator_metadata": {}},
        {"label_block_lists": {}},
        {"label_allow_lists": {}},
        {"docx_image_policy_name": docx_image_policy.ignore},
        {"docx_comment_policy_name": docx_comment_policy.ignore},
        {"docx_table_policy_name": docx_table_policy.remove},
        {"pdf_signature_policy_name": pdf_signature_policy.ignore},
        {"pdf_synth_mode_policy_name": pdf_synth_mode_policy.V5},
    ],
    ids=lambda value: next(iter(value)),
)
def test_copying_cannot_be_combined_with_a_setting(edit_args):
    client = RecordingHttpClient()
    dataset = make_dataset(client, {})

    with pytest.raises(BadArgumentsException):
        dataset.edit(copy_from_dataset=dataset, **edit_args)
    assert client.request_data is None
