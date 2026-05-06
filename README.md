# procwatch-pid

Watches a pid file and relaunches a command when the recorded process is gone.

```
python -m procwatch.cli run/app.pid --restart run/app --interval 2 --max-restarts 3
```

Exit codes: 0 clean stop, 2 bad usage, 3 restarts exhausted.
