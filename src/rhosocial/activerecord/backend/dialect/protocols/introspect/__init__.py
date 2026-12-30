"""Reading the catalogue, and controlling transactions.

Introspection is split into four families, each a same-stem protocol/mixin
pair whose stem is the family name ending in ``Introspection``. The umbrella
switch sits in :mod:`~.container`, whose group is the ``introspection``
container rather than a fifth family:

* :mod:`~.structure` -- what the catalogue declares an object to be;
* :mod:`~.operational_stats` -- how the objects have behaved;
* :mod:`~.data_profile` -- what the rows in a column look like;
* :mod:`~.ddl_extraction` -- the text that would recreate an object.

Each family formats the queries that read a live engine's catalogue, which is
the opposite direction from every other protocol here: it creates a query
rather than reading an expression the caller supplied. The families are split
by the question asked -- declaration, behaviour, data, retained text -- so a
dialect can answer one without claiming the others.

``TransactionControlSupport`` belongs beside them only because both describe
the session rather than a statement about objects.
"""

from .container import IntrospectionContainerSupport
from .structure import StructureIntrospectionSupport
from .operational_stats import (
    OperationalStatsIntrospectionSupport,
)
from .data_profile import DataProfileIntrospectionSupport
from .ddl_extraction import DdlExtractionIntrospectionSupport
from .transaction import TransactionControlSupport

__all__ = [
    "IntrospectionContainerSupport",
    "StructureIntrospectionSupport",
    "OperationalStatsIntrospectionSupport",
    "DataProfileIntrospectionSupport",
    "DdlExtractionIntrospectionSupport",
    "TransactionControlSupport",
]
