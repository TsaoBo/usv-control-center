"""資料存取層。只有這裡可以使用 AsyncSession 執行查詢（CLAUDE.md 規則 4）。

services 透過 UnitOfWork 取得各資料表的 repository，不直接接觸 session。
"""
