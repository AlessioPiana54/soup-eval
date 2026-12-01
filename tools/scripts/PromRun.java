/** Esegue la CLI di ProM e termina la JVM a fine script (la CLI standard non esce). Uso: PromRun -f script.txt */
public class PromRun {
    public static void main(String[] args) throws Throwable {
        long t0 = System.nanoTime();
        org.processmining.contexts.cli.CLI.main(args);
        System.out.println("PROMRUN total_wall_s=" + (System.nanoTime() - t0) / 1e9);
        System.out.flush();
        System.exit(0);
    }
}
