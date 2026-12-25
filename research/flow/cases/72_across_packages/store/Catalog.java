package store;

public class Catalog {
    private int tables;
    private int indexed;

    public void setTables(int value) {
        tables = value;
    }

    public void setIndexed(int value) {
        indexed = value;
    }

    public int tableCount() {
        return tables;
    }
}
