# Samples

Runnable samples will be added with the client milestones they exercise. A sample must use the released or local
client package, contain no credentials beyond documented local-development defaults, and run in CI before it is
presented as working.

## Library

[`library/main.py`](library/main.py) appends, reads and concurrency-checks events, and shows a reducer, a
projection, a reactor and a unique constraint at work. With a development kernel on port 35000:

```shell
python Samples/library/main.py
```
