package store;

public class Loader {
    public static void load(Catalog catalog) {
        catalog.setTables(12); // CAUSE: 12 -> 13
    }

    public static void index(Catalog catalog) { // NOT
        catalog.setIndexed(1); // EDIT: (1) -> (2)
    }
}
