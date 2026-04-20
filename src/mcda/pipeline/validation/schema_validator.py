"""
Schema validator for Marvel Champions data.

Validates data against Pydantic schemas and provides detailed error reporting.
"""
from typing import List, Dict, Any, Tuple, Optional
from pydantic import ValidationError, validate_model
from mcda.pipeline.validation.schemas import CardSchema, ScenarioSchema, DataVersionSchema
from loguru import logger
import pandas as pd
from dataclasses import dataclass
from datetime import datetime


@dataclass
class ValidationResult:
    """
    Result of data validation.

    Contains validation status, error details, and summary statistics.
    """
    is_valid: bool
    total_records: int
    valid_records: int
    invalid_records: int
    errors: List[Dict[str, Any]]
    warnings: List[Dict[str, Any]]
    validation_timestamp: datetime = datetime.utcnow()

    @property
    def success_rate(self) -> float:
        """Calculate validation success rate."""
        if self.total_records == 0:
            return 0.0
        return self.valid_records / self.total_records

    @property
    def quality_score(self) -> float:
        """Calculate overall data quality score (0-1)."""
        return self.success_rate

    def to_dict(self) -> Dict[str, Any]:
        """Convert validation result to dictionary."""
        return {
            'is_valid': self.is_valid,
            'total_records': self.total_records,
            'valid_records': self.valid_records,
            'invalid_records': self.invalid_records,
            'success_rate': round(self.success_rate, 4),
            'quality_score': round(self.quality_score, 4),
            'error_count': len(self.errors),
            'warning_count': len(self.warnings),
            'validation_timestamp': self.validation_timestamp.isoformat(),
        }


class SchemaValidator:
    """
    Validates Marvel Champions data against defined schemas.

    Provides comprehensive validation with detailed error reporting and
    data quality metrics.
    """

    def __init__(self, strict_mode: bool = True):
        """
        Initialize schema validator.

        Args:
            strict_mode: If True, raises exceptions on validation errors
        """
        self.strict_mode = strict_mode

    def validate_card(self, card_data: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[CardSchema]]:
        """
        Validate a single card against CardSchema.

        Args:
            card_data: Dictionary containing card data

        Returns:
            Tuple of (is_valid, error_message, validated_card)
        """
        try:
            card = CardSchema(**card_data)
            return True, None, card
        except ValidationError as e:
            error_msg = self._format_validation_error(card_data.get('code', 'unknown'), e)
            return False, error_msg, None
        except Exception as e:
            error_msg = f"Unexpected error validating card {card_data.get('code', 'unknown')}: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, None

    def validate_scenario(self, scenario_data: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[ScenarioSchema]]:
        """
        Validate a single scenario against ScenarioSchema.

        Args:
            scenario_data: Dictionary containing scenario data

        Returns:
            Tuple of (is_valid, error_message, validated_scenario)
        """
        try:
            scenario = ScenarioSchema(**scenario_data)

            # Additional validation: scenario_id should be in mandatory_sets
            if scenario.scenario_id not in scenario.mandatory_sets:
                msg = f"Scenario ID '{scenario.scenario_id}' must be in mandatory_sets: {scenario.mandatory_sets}"
                return False, msg, None

            return True, None, scenario
        except ValidationError as e:
            error_msg = self._format_validation_error(scenario_data.get('scenario_id', 'unknown'), e)
            return False, error_msg, None
        except Exception as e:
            error_msg = f"Unexpected error validating scenario {scenario_data.get('scenario_id', 'unknown')}: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, None

    def validate_cards_dataframe(self, df: pd.DataFrame) -> ValidationResult:
        """
        Validate entire DataFrame of cards.

        Args:
            df: Pandas DataFrame containing card data

        Returns:
            ValidationResult with detailed error information
        """
        errors = []
        warnings = []
        valid_count = 0

        logger.info(f"Validating {len(df)} cards...")

        for idx, row in df.iterrows():
            card_dict = row.to_dict()

            # Handle NaN values
            card_dict = {k: v for k, v in card_dict.items() if pd.notna(v)}

            is_valid, error_msg, validated_card = self.validate_card(card_dict)

            if is_valid:
                valid_count += 1
            else:
                errors.append({
                    'row_index': idx,
                    'card_code': card_dict.get('code', 'unknown'),
                    'error': error_msg,
                })

                if self.strict_mode:
                    logger.error(f"Validation failed for card {card_dict.get('code')}: {error_msg}")

        # Check for warnings
        if len(df) > 0:
            # Check for duplicate codes
            duplicate_codes = df[df.duplicated(subset=['code'], keep=False)]
            if not duplicate_codes.empty:
                for _, dup_row in duplicate_codes.iterrows():
                    warnings.append({
                        'type': 'duplicate_code',
                        'card_code': dup_row['code'],
                        'message': f"Duplicate card code found: {dup_row['code']}"
                    })

        total_records = len(df)
        invalid_count = total_records - valid_count
        is_valid = (invalid_count == 0)

        result = ValidationResult(
            is_valid=is_valid,
            total_records=total_records,
            valid_records=valid_count,
            invalid_records=invalid_count,
            errors=errors,
            warnings=warnings
        )

        logger.info(f"Validation complete: {valid_count}/{total_records} valid ({result.success_rate:.1%})")

        if self.strict_mode and not is_valid:
            raise ValueError(f"Card validation failed with {invalid_count} errors")

        return result

    def validate_scenarios_dataframe(self, df: pd.DataFrame) -> ValidationResult:
        """
        Validate entire DataFrame of scenarios.

        Args:
            df: Pandas DataFrame containing scenario data

        Returns:
            ValidationResult with detailed error information
        """
        errors = []
        warnings = []
        valid_count = 0

        logger.info(f"Validating {len(df)} scenarios...")

        for idx, row in df.iterrows():
            scenario_dict = row.to_dict()

            # Handle NaN values in arrays
            for field in ['mandatory_sets', 'optional_sets', 'starting_envs', 'starting_sides']:
                if pd.isna(scenario_dict.get(field)):
                    scenario_dict[field] = []

            is_valid, error_msg, validated_scenario = self.validate_scenario(scenario_dict)

            if is_valid:
                valid_count += 1
            else:
                errors.append({
                    'row_index': idx,
                    'scenario_id': scenario_dict.get('scenario_id', 'unknown'),
                    'error': error_msg,
                })

                if self.strict_mode:
                    logger.error(f"Validation failed for scenario {scenario_dict.get('scenario_id')}: {error_msg}")

        total_records = len(df)
        invalid_count = total_records - valid_count
        is_valid = (invalid_count == 0)

        result = ValidationResult(
            is_valid=is_valid,
            total_records=total_records,
            valid_records=valid_count,
            invalid_records=invalid_count,
            errors=errors,
            warnings=warnings
        )

        logger.info(f"Validation complete: {valid_count}/{total_records} valid ({result.success_rate:.1%})")

        if self.strict_mode and not is_valid:
            raise ValueError(f"Scenario validation failed with {invalid_count} errors")

        return result

    def validate_json_file(self, file_path: str, data_type: str = 'cards') -> ValidationResult:
        """
        Validate JSON file containing Marvel Champions data.

        Args:
            file_path: Path to JSON file
            data_type: Type of data ('cards' or 'scenarios')

        Returns:
            ValidationResult with detailed error information
        """
        import json
        from pathlib import Path

        logger.info(f"Validating JSON file: {file_path}")

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if not isinstance(data, list):
                return ValidationResult(
                    is_valid=False,
                    total_records=1,
                    valid_records=0,
                    invalid_records=1,
                    errors=[{'file': file_path, 'error': 'JSON data must be a list of objects'}],
                    warnings=[]
                )

            if data_type == 'cards':
                df = pd.DataFrame(data)
                return self.validate_cards_dataframe(df)
            elif data_type == 'scenarios':
                # For scenarios, we'd need to handle the different structure
                # This is a placeholder for future implementation
                return ValidationResult(
                    is_valid=True,
                    total_records=len(data),
                    valid_records=len(data),
                    invalid_records=0,
                    errors=[],
                    warnings=[]
                )
            else:
                raise ValueError(f"Unknown data type: {data_type}")

        except Exception as e:
            logger.error(f"Error validating JSON file {file_path}: {e}")
            return ValidationResult(
                is_valid=False,
                total_records=0,
                valid_records=0,
                invalid_records=0,
                errors=[{'file': file_path, 'error': str(e)}],
                warnings=[]
            )

    def _format_validation_error(self, identifier: str, error: ValidationError) -> str:
        """
        Format Pydantic validation error into readable message.

        Args:
            identifier: Card/scenario identifier
            error: Pydantic ValidationError

        Returns:
            Formatted error message
        """
        errors = []
        for err in error.errors():
            loc = ' -> '.join(str(l) for l in err['loc'])
            msg = f"{loc}: {err['msg']}"
            errors.append(msg)

        return f"Validation failed for {identifier}: " + "; ".join(errors)


def validate_cards_from_parquet(parquet_path: str, strict_mode: bool = True) -> ValidationResult:
    """
    Validate cards data from Parquet file.

    Convenience function for common validation use case.

    Args:
        parquet_path: Path to Parquet file containing cards data
        strict_mode: Whether to raise exception on validation failure

    Returns:
        ValidationResult with validation details
    """
    validator = SchemaValidator(strict_mode=strict_mode)
    df = pd.read_parquet(parquet_path)
    return validator.validate_cards_dataframe(df)


def validate_scenarios_from_parquet(parquet_path: str, strict_mode: bool = True) -> ValidationResult:
    """
    Validate scenarios data from Parquet file.

    Convenience function for common validation use case.

    Args:
        parquet_path: Path to Parquet file containing scenarios data
        strict_mode: Whether to raise exception on validation failure

    Returns:
        ValidationResult with validation details
    """
    validator = SchemaValidator(strict_mode=strict_mode)
    df = pd.read_parquet(parquet_path)
    return validator.validate_scenarios_dataframe(df)