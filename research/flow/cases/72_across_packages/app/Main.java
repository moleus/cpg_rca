package app;

import store.Catalog;
import store.Loader;

public class Main {
    public static void main(String[] args) {
        Catalog catalog = new Catalog();
        Loader.load(catalog);
        Loader.index(catalog);
        System.out.println("tables=" + catalog.tableCount()); // LOG
    }
}
