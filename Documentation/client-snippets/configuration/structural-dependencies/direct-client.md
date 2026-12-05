```python
from cratis_chronicle import Artifacts, ChronicleClient, ChronicleConnectionOptions


def create(options: ChronicleConnectionOptions, my_artifacts: Artifacts) -> ChronicleClient:
    return ChronicleClient(options, artifacts=my_artifacts)
```
