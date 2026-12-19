```python
# Register MonthlyRevenueReportReducer before looking up a report.
# The by-key read computes the report on demand from that key's events.
report = await store.read_models.get_instance_by_key(MonthlyRevenueReport, report_id)
```
