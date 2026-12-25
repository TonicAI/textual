import pytest

from tonic_textual.classes.dataset import Dataset
from tonic_textual.classes.generator_metadata.age_shift_metadata import AgeShiftMetadata
from tonic_textual.classes.generator_metadata.person_age_generator_metadata import (
    PersonAgeGeneratorMetadata,
)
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


# The API replaces the stored metadata with whatever is sent, and keeps it when nothing is sent.
def test_edit_without_generator_metadata_does_not_send_it():
    assert "generatorMetadata" not in get_edit_request(name="renamed")


def test_edit_with_generator_metadata_sends_it():
    request = get_edit_request(generator_metadata=AGE_METADATA)

    assert request["generatorMetadata"] == {
        PiiType.PERSON_AGE: AGE_METADATA[PiiType.PERSON_AGE].to_payload()
    }


def test_edit_with_empty_generator_metadata_clears_it():
    assert get_edit_request(generator_metadata={})["generatorMetadata"] == {}


def test_copying_a_dataset_without_generator_metadata_clears_it():
    source = make_dataset(RecordingHttpClient(), {})

    assert get_edit_request(copy_from_dataset=source)["generatorMetadata"] == {}
