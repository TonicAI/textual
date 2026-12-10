from typing import List, Tuple, Dict

from tonic_textual.classes.common_api_responses.replacement import Replacement
from tonic_textual.classes.redact_api_responses.redaction_response import (
    RedactionResponse,
)


class BaseHelper(object):
    """
    Returns a list of tuples. Each tuple contains the start and end position of a given piece of text in the now full text transcript we create.
    If the conversation is represented as:
    {
        "conversations": [
            {"role":"customer", "text": "Hi, this is Adam"},
            {"role":"agent", "text": "Hi Adam, nice to meet you this is Jane."},
        ]
    }
    Then the list we return would have two tuples.  The first would be (0, 16) and the second from (17, 39)
    """

    @staticmethod
    def get_start_and_ends(text_list: List[str]) -> List[Tuple[int, int]]:
        start_and_ends = []
        acc = 0
        for text in text_list:
            start_and_ends.append((acc, acc + len(text)))
            acc = acc + len(text) + 1
        return start_and_ends

    """
    Takes the list of entities returned by passing the entire conversation as a single piece of text and offsets the start/end positions to be relative to entities location in the singular piece of text in the JSON.

    If the conversation is represented by:
    {
        "conversations": [
            {"role":"customer", "text": "Hi, this is Adam"},
            {"role":"agent", "text": "Hi Adam, nice to meet you this is Jane."},
        ]
    }  

    Then the entity the text sent to Textual would be  

    Hi, this is Adam
    Hi Adam, nice to meet you this is Jane.

    The first entity response would be for 'Adam' on line 1. We don't need to shift anything. 
    The second and third entities are on line 2.  'Adam' should have a start position of 3 but in fact it is 19 since the Textual response is relative to the start of the entire conversation.  The below code offsets to fix this.
    It also adds a new property to the entity called 'idx' which corresponds to which item in the conversational array the entity belongs.
    
    """

    @staticmethod
    def offset_entities(
        redaction_response: RedactionResponse,
        start_and_ends_original: List[Tuple[int, int]],
        start_and_ends_redacted: List[Tuple[int, int]],
    ) -> Dict[int, List[Replacement]]:
        """
        Maps entities found in the joined text onto the lines they appear on.

        An entity that crosses line boundaries yields one Replacement per line it touches. Each of
        those carries the complete entity text and the complete replacement text, because
        get_redacted_lines writes the full replacement on every line the entity touches.

        For every Replacement on a line, start and end are offsets into the original line, and
        new_start and new_end are offsets into the redacted line, so that
        redacted_line[new_start:new_end] == new_text.
        """
        offset_entities = {}

        for line_idx, (line_start, line_end) in enumerate(start_and_ends_original):
            line_entities = []
            for entity in redaction_response.de_identify_results:
                if entity["start"] < line_end and entity["end"] > line_start:
                    start_in_line = max(0, entity["start"] - line_start)
                    end_in_line = min(line_end, entity["end"]) - line_start
                    line_entities.append((start_in_line, end_in_line, entity))

            if not line_entities:
                continue

            line_entities.sort(key=lambda e: e[0])

            # How far the text after the entities seen so far has moved in the redacted line.
            position_shift = 0
            replacements = []
            for start_in_line, end_in_line, entity in line_entities:
                new_start = start_in_line + position_shift
                new_end = new_start + len(entity["new_text"])
                position_shift = new_end - end_in_line

                replacements.append(
                    Replacement(
                        start_in_line,
                        end_in_line,
                        new_start,
                        new_end,
                        entity["label"],
                        entity["text"],
                        entity["score"],
                        entity["language"],
                        entity["new_text"],
                        None,
                        None,
                        None,
                    )
                )

            offset_entities[line_idx] = replacements

        return offset_entities

    """
    Computes the length difference between an original piece of text and a redacted/synthesized piece of text
    """

    @staticmethod
    def get_line_length_difference(
        idx: int,
        start_and_ends: List[Tuple[int, int]],
        redaction_response: RedactionResponse,
    ) -> int:
        start = start_and_ends[idx][0]
        end = start_and_ends[idx][1]

        entities = []
        for entity in redaction_response.de_identify_results:
            entity_start = entity["start"]
            entity_end = entity["end"]
            if entity_start < end and entity_end > start:
                entities.append(entity)

        acc = 0
        for entity in entities:
            # For multi-line entities spanning this line, we need special handling
            entity_start = entity["start"]
            entity_end = entity["end"]

            # If this entity spans multiple lines
            if entity_start < start or entity_end > end:
                # For multi-line entities, use the full replacement text
                # minus the length of the original text in this line
                line_overlap_start = max(entity_start, start)
                line_overlap_end = min(entity_end, end)
                original_length = line_overlap_end - line_overlap_start
                new_length = len(entity["new_text"])

                acc = acc + (new_length - original_length)
            else:
                # Single line entity - simpler case
                acc = acc + (len(entity["new_text"]) - len(entity["text"]))

        return acc

    """
    Creates redacted lines by directly replacing the entities in each line with their replacement text.
    For multi-line entities, the full replacement text is used on each affected line.
    """

    @staticmethod
    def get_redacted_lines(
        redaction_response: RedactionResponse, start_and_ends: List[Tuple[int, int]]
    ) -> List[str]:
        """
        Creates redacted lines by replacing entities within each line.
        For multi-line entities, each affected line gets the complete replacement text.

        This version properly handles the case where a line contains both a partial entity
        at the beginning and complete entities later in the line, by correctly adjusting
        the positions of subsequent entities based on the length changes of earlier replacements.
        """
        original_text = redaction_response.original_text

        # Process each line separately
        redacted_lines = []

        for line_idx, (line_start, line_end) in enumerate(start_and_ends):
            # Get the original line text
            line_text = original_text[line_start:line_end]

            # Collect replacements for this line
            line_replacements = []

            # Find entities that affect this line
            for entity in redaction_response.de_identify_results:
                entity_start = entity["start"]
                entity_end = entity["end"]
                entity_text = entity["text"]
                entity_replacement = entity["new_text"]

                # Check if this entity affects this line
                if entity_start < line_end and entity_end > line_start:
                    # Calculate the portion of this entity on this line
                    start_in_line = max(0, entity_start - line_start)
                    end_in_line = min(line_end - line_start, entity_end - line_start)

                    # Get the text portion in this line
                    portion_text = line_text[start_in_line:end_in_line]

                    # Add to line replacements
                    line_replacements.append(
                        {
                            "start": start_in_line,
                            "end": end_in_line,
                            "text": portion_text,
                            "replacement": entity_replacement,  # Full replacement text
                            "entity_text": entity_text,  # Original full entity
                        }
                    )

            # Sort replacements by start position (from left to right)
            line_replacements = sorted(line_replacements, key=lambda r: r["start"])

            # Apply replacements from right to left to maintain position integrity
            result = line_text

            # Process replacements from right to left
            for rep in sorted(
                line_replacements, key=lambda r: r["start"], reverse=True
            ):
                # Replace the specific portion with the full replacement text
                result = (
                    result[: rep["start"]] + rep["replacement"] + result[rep["end"] :]
                )

            redacted_lines.append(result)

        return redacted_lines
