public final class Cases {
    static void mark(String token) {
        System.out.print(token);
    }

    static int plain(boolean b) {
        mark("A");
        if (b) {
            mark("B");
            return 1;
        }
        mark("D");
        return 2;
    }

    static int assigned(String s) {
        mark("A");
        int x;
        try {
            x = Integer.parseInt(s);
        } catch (NumberFormatException e) {
            mark("C");
            return 0;
        }
        mark("S");
        return x;
    }

    static int direct(String s) {
        mark("A");
        try {
            return Integer.parseInt(s);
        } catch (NumberFormatException e) {
            mark("C");
            return 0;
        }
    }

    static int cleanup(String s) {
        mark("A");
        try {
            return Integer.parseInt(s);
        } finally {
            mark("F");
        }
    }

    static int combined(String s) {
        mark("A");
        try {
            return Integer.parseInt(s);
        } catch (NumberFormatException e) {
            mark("C");
            return 0;
        } finally {
            mark("F");
        }
    }

    static int branch(boolean b, String s) {
        mark("A");
        try {
            if (b) {
                mark("B");
                return Integer.parseInt(s);
            }
            mark("D");
            return 3;
        } catch (NumberFormatException e) {
            mark("C");
            return 0;
        } finally {
            mark("F");
        }
    }

    static int nested(boolean b, String s) {
        mark("A");
        if (b) {
            mark("B");
            try {
                return Integer.parseInt(s);
            } catch (NumberFormatException e) {
                mark("C");
                return 0;
            } finally {
                mark("F");
            }
        }
        mark("D");
        return 3;
    }

    static int retry(String s, String t) {
        mark("A");
        try {
            try {
                return Integer.parseInt(s);
            } catch (NumberFormatException e) {
                mark("C");
                return Integer.parseInt(t);
            } finally {
                mark("F");
            }
        } catch (NumberFormatException e) {
            mark("E");
            return 0;
        }
    }

    static int mismatch(String s) {
        mark("A");
        try {
            return Integer.parseInt(s);
        } catch (ArithmeticException e) {
            mark("W");
            return 2;
        } catch (NumberFormatException e) {
            mark("C");
            return 0;
        }
    }

    static int safe(int n) {
        mark("A");
        try {
            return Math.abs(n);
        } catch (ArithmeticException e) {
            mark("W");
            return 2;
        }
    }

    static int override(String s) {
        mark("A");
        try {
            return Integer.parseInt(s);
        } finally {
            mark("F");
            return 7;
        }
    }

    static int two(String s, String t) {
        mark("A");
        try {
            return Integer.parseInt(s) + Integer.parseInt(t);
        } catch (NumberFormatException e) {
            mark("C");
            return 0;
        }
    }

    static int bounded(String[] words) {
        mark("A");
        for (String word : words) {
            mark("B");
            try {
                return Integer.parseInt(word);
            } catch (NumberFormatException e) {
                mark("C");
            } finally {
                mark("F");
            }
        }
        mark("D");
        return 0;
    }

    static int bare(String s) {
        mark("A");
        try {
            return Integer.parseInt(s);
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    static int twins(String s) {
        mark("A");
        try {
            return Integer.parseInt(s);
        } catch (ArithmeticException e) {
            return 2;
        } catch (NumberFormatException e) {
            return 0;
        }
    }

    static int duplicate(boolean b) {
        mark("A");
        if (b) {
            return 1;
        }
        return 2;
    }

    static int noThrow(int x) {
        mark("A");
        try {
            return x;
        } finally {
            mark("F");
        }
    }
}
