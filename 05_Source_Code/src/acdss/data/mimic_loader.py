"""MIMIC-IV cohort loader (Layer 1 — Data).

Loads a de-identified patient record from a PostgreSQL instance holding the
MIMIC-IV schema. Access to MIMIC-IV requires PhysioNet credentialing and a signed
data-use agreement; only de-identified data may be processed here.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from acdss.config import settings


class VitalSign(BaseModel):
    """A single time-stamped observation (vitals, labs)."""

    label: str
    value: float
    unit: str | None = None
    charttime: datetime


class PatientRecord(BaseModel):
    """De-identified patient snapshot assembled from MIMIC-IV tables."""

    patient_id: str
    age: int | None = None
    sex: str | None = None
    admission_dx: str | None = None
    vitals: list[VitalSign] = Field(default_factory=list)
    labs: list[VitalSign] = Field(default_factory=list)
    medications: list[str] = Field(default_factory=list)
    problem_list: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list, description="De-identified clinical note text.")


class MimicLoader:
    """Read patient records from the MIMIC-IV Postgres schema.

    A thin data-access layer. Keep SQL here so the rest of the system depends
    only on :class:`PatientRecord`.
    """

    def __init__(self, db_url: str | None = None, schema: str | None = None) -> None:
        self.db_url = db_url or settings.db_url
        self.schema = schema or settings.mimic_schema
        # TODO: open a psycopg connection/pool lazily.
        self._conn = None

    def load_patient(self, patient_id: str) -> PatientRecord:
        """Assemble a :class:`PatientRecord` for ``patient_id``.

        Implementation outline:
          1. Query ``{schema}.patients`` / ``admissions`` for demographics + dx.
          2. Query ``chartevents`` / ``labevents`` for vitals and labs.
          3. Query ``prescriptions`` for medications.
          4. Pull de-identified ``noteevents`` text.
        """
        # TODO: implement extraction queries.
        raise NotImplementedError

    def load_cohort(self, limit: int = 100) -> list[str]:
        """Return a list of eligible patient ids for a study cohort.

        TODO: apply inclusion/exclusion criteria (e.g. ICU stay length, age).
        """
        raise NotImplementedError

    def stream_vitals(self, patient_id: str) -> list[VitalSign]:
        """Return the ordered vital-sign series used by the Monitoring agent.

        TODO: query chartevents for the monitored item ids and order by charttime.
        """
        raise NotImplementedError
