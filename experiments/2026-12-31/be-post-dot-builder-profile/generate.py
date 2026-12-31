"""Generate one ordinary Java workload with shared callees and per-entry logs."""
from pathlib import Path

entries = 160
steps = 8
code = """import java.util.logging.Logger;

public final class Orders {
    private static final Logger LOG = Logger.getLogger("orders");

    private static int total(int amount) {
        LOG.info("computing total");
"""
for i in range(steps):
    code += f"        amount = adjust{i}(amount);\n"
code += """        return amount;
    }
"""
for i in range(steps):
    code += f"""
    private static int adjust{i}(int amount) {{
        if (amount < 0) return 0;
        return amount + {i+1};
    }}
"""
for i in range(entries):
    code += f"""
    public int price{i}(int amount) {{
        LOG.info("pricing item {i}");
        return total(amount);
    }}
"""
Path("synthetic").mkdir()
Path("synthetic/Orders.java").write_text(code + "}\n", encoding="utf-8")
