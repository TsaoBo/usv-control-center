"""資料存取層。只有這裡可以使用 AsyncSession 執行查詢（CLAUDE.md 規則 4）。

建議每張表一個模組：users.py、missions.py、telemetry.py、commands.py、events.py。
"""
