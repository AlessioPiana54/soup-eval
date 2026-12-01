import org.processmining.framework.boot.Boot;
import org.processmining.framework.packages.PackageDescriptor;
import org.processmining.framework.packages.PackageManager;

/** Installa pacchetti ProM senza GUI. Uso: java ... PromInstall <NomePacchetto> [...] ; cwd = cartella di ProM. */
public class PromInstall {
    public static void main(String[] args) throws Exception {
        PackageManager pm = PackageManager.getInstance();
        pm.initialize(Boot.Level.ERROR);
        pm.setCanceller(new PackageManager.Canceller() {
            public boolean isCancelled() { return false; }
        });
        long t0 = System.nanoTime();
        pm.update(true, Boot.Level.ERROR);
        System.out.println("repository aggiornati in " + (System.nanoTime() - t0) / 1e9 + " s; disponibili: " + pm.getAvailablePackages().size());
        PackageDescriptor[] r = pm.findOrInstallPackages(args);
        for (PackageDescriptor d : r) System.out.println("OK " + d.getName() + " " + d.getVersion());
        System.out.println("installati: " + pm.getInstalledPackages().size());
        System.exit(0);
    }
}
