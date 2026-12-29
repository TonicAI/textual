from tonic_textual.classes.generator_metadata.age_shift_metadata import AgeShiftMetadata
from tonic_textual.classes.generator_metadata.base_metadata import BaseMetadata
from tonic_textual.classes.generator_metadata.date_time_generator_metadata import DateTimeGeneratorMetadata
from tonic_textual.classes.generator_metadata.email_generator_metadata import EmailGeneratorMetadata
from tonic_textual.classes.generator_metadata.hipaa_address_generator_metadata import HipaaAddressGeneratorMetadata
from tonic_textual.classes.generator_metadata.name_generator_metadata import NameGeneratorMetadata
from tonic_textual.classes.generator_metadata.numeric_value_generator_metadata import NumericValueGeneratorMetadata
from tonic_textual.classes.generator_metadata.person_age_generator_metadata import PersonAgeGeneratorMetadata
from tonic_textual.classes.generator_metadata.phone_number_generator_metadata import PhoneNumberGeneratorMetadata
from tonic_textual.enums.pii_type import PiiType


def every_kind_of_generator_metadata():
    return {
        PiiType.NAME_GIVEN: NameGeneratorMetadata(preserve_gender=True, swaps={"Ann": "Eve"}),
        PiiType.EMAIL_ADDRESS: EmailGeneratorMetadata(preserve_domain=True),
        PiiType.PHONE_NUMBER: PhoneNumberGeneratorMetadata(use_us_phone_number_generator=True),
        PiiType.LOCATION_ZIP: HipaaAddressGeneratorMetadata(use_three_digit_zips=True),
        PiiType.NUMERIC_VALUE: NumericValueGeneratorMetadata(use_oracle_integer_pk_generator=True),
        PiiType.DATE_TIME: DateTimeGeneratorMetadata(apply_constant_shift_to_document=True),
        PiiType.PERSON_AGE: PersonAgeGeneratorMetadata(metadata=AgeShiftMetadata(age_shift_in_years=10)),
        PiiType.ORGANIZATION: BaseMetadata(constant_value="ACME"),
    }


def assert_has_every_kind_of_generator_metadata(dataset):
    metadata = dataset.generator_metadata
    assert metadata["NAME_GIVEN"].preserve_gender is True
    assert metadata["NAME_GIVEN"].swaps == {"Ann": "Eve"}
    assert metadata["EMAIL_ADDRESS"].preserve_domain is True
    assert metadata["PHONE_NUMBER"].use_us_phone_number_generator is True
    assert metadata["LOCATION_ZIP"].use_three_digit_zips is True
    assert metadata["NUMERIC_VALUE"].use_oracle_integer_pk_generator is True
    assert metadata["DATE_TIME"].apply_constant_shift_to_document is True
    assert metadata["PERSON_AGE"].metadata.age_shift_in_years == 10
    assert metadata["ORGANIZATION"].constant_value == "ACME"
