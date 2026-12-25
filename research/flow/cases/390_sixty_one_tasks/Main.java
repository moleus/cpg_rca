public class Main {
    static final Logger LOG = new Logger();
    static String state = "none";

    public static void main(String[] args) {
        start(new Task1());
        LOG.info(state); // LOG
        ping();
    }

    static <T extends Runnable> void start(T task) {
        if (enabled()) {
            task.run();
        }
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Task1 implements Runnable { public void run() { Main.state = "1"; } }
class Task2 implements Runnable { public void run() { Main.state = "2"; } }
class Task3 implements Runnable { public void run() { Main.state = "3"; } }
class Task4 implements Runnable { public void run() { Main.state = "4"; } }
class Task5 implements Runnable { public void run() { Main.state = "5"; } }
class Task6 implements Runnable { public void run() { Main.state = "6"; } }
class Task7 implements Runnable { public void run() { Main.state = "7"; } }
class Task8 implements Runnable { public void run() { Main.state = "8"; } }
class Task9 implements Runnable { public void run() { Main.state = "9"; } }
class Task10 implements Runnable { public void run() { Main.state = "10"; } }
class Task11 implements Runnable { public void run() { Main.state = "11"; } }
class Task12 implements Runnable { public void run() { Main.state = "12"; } }
class Task13 implements Runnable { public void run() { Main.state = "13"; } }
class Task14 implements Runnable { public void run() { Main.state = "14"; } }
class Task15 implements Runnable { public void run() { Main.state = "15"; } }
class Task16 implements Runnable { public void run() { Main.state = "16"; } }
class Task17 implements Runnable { public void run() { Main.state = "17"; } }
class Task18 implements Runnable { public void run() { Main.state = "18"; } }
class Task19 implements Runnable { public void run() { Main.state = "19"; } }
class Task20 implements Runnable { public void run() { Main.state = "20"; } }
class Task21 implements Runnable { public void run() { Main.state = "21"; } }
class Task22 implements Runnable { public void run() { Main.state = "22"; } }
class Task23 implements Runnable { public void run() { Main.state = "23"; } }
class Task24 implements Runnable { public void run() { Main.state = "24"; } }
class Task25 implements Runnable { public void run() { Main.state = "25"; } }
class Task26 implements Runnable { public void run() { Main.state = "26"; } }
class Task27 implements Runnable { public void run() { Main.state = "27"; } }
class Task28 implements Runnable { public void run() { Main.state = "28"; } }
class Task29 implements Runnable { public void run() { Main.state = "29"; } }
class Task30 implements Runnable { public void run() { Main.state = "30"; } }
class Task31 implements Runnable { public void run() { Main.state = "31"; } }
class Task32 implements Runnable { public void run() { Main.state = "32"; } }
class Task33 implements Runnable { public void run() { Main.state = "33"; } }
class Task34 implements Runnable { public void run() { Main.state = "34"; } }
class Task35 implements Runnable { public void run() { Main.state = "35"; } }
class Task36 implements Runnable { public void run() { Main.state = "36"; } }
class Task37 implements Runnable { public void run() { Main.state = "37"; } }
class Task38 implements Runnable { public void run() { Main.state = "38"; } }
class Task39 implements Runnable { public void run() { Main.state = "39"; } }
class Task40 implements Runnable { public void run() { Main.state = "40"; } }
class Task41 implements Runnable { public void run() { Main.state = "41"; } }
class Task42 implements Runnable { public void run() { Main.state = "42"; } }
class Task43 implements Runnable { public void run() { Main.state = "43"; } }
class Task44 implements Runnable { public void run() { Main.state = "44"; } }
class Task45 implements Runnable { public void run() { Main.state = "45"; } }
class Task46 implements Runnable { public void run() { Main.state = "46"; } }
class Task47 implements Runnable { public void run() { Main.state = "47"; } }
class Task48 implements Runnable { public void run() { Main.state = "48"; } }
class Task49 implements Runnable { public void run() { Main.state = "49"; } }
class Task50 implements Runnable { public void run() { Main.state = "50"; } }
class Task51 implements Runnable { public void run() { Main.state = "51"; } }
class Task52 implements Runnable { public void run() { Main.state = "52"; } }
class Task53 implements Runnable { public void run() { Main.state = "53"; } }
class Task54 implements Runnable { public void run() { Main.state = "54"; } }
class Task55 implements Runnable { public void run() { Main.state = "55"; } }
class Task56 implements Runnable { public void run() { Main.state = "56"; } }
class Task57 implements Runnable { public void run() { Main.state = "57"; } }
class Task58 implements Runnable { public void run() { Main.state = "58"; } }
class Task59 implements Runnable { public void run() { Main.state = "59"; } }
class Task60 implements Runnable { public void run() { Main.state = "60"; } }
class Task61 implements Runnable { public void run() { Main.state = "61"; } }
