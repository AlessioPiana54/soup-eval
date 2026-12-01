import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import org.processmining.ocel.discovery.AnnotatedModel;
import org.processmining.ocel.discovery.Endpoint;
import org.processmining.ocel.discovery.ModelEdge;
import org.processmining.ocel.discovery.ModelEndActivities;
import org.processmining.ocel.discovery.ModelStartActivities;
import org.processmining.ocel.annotations.EdgesMeasures;
import org.processmining.ocel.importers.OCEL2JSONImporter;
import org.processmining.ocel.ocelobjects.OcelEventLog;
import org.processmining.ocel.ocelobjects.OcelObjectType;

/**
 * Verifica del modello di ProM: importa un OCEL 2.0 JSON, costruisce l'AnnotatedModel (lo stesso oggetto restituito dal plugin
 * oc_pm_discovery: DiscoveryPlugin.getModel fa solo new AnnotatedModel(log)) e lo serializza in JSON.
 * Uso: PromExport <ocel.json> <out.json>. Non e' una misura di tempo.
 */
public class PromExport {
    static String q(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            if (c == '"' || c == '\\') b.append('\\').append(c);
            else if (c < 32) b.append(String.format("\\u%04x", (int) c));
            else b.append(c);
        }
        return b.append('"').toString();
    }

    public static void main(String[] args) throws Throwable {
        long t0 = System.nanoTime();
        OcelEventLog log = new OCEL2JSONImporter().doImportFromStream(new FileInputStream(args[0]));
        long t1 = System.nanoTime();
        AnnotatedModel m = new AnnotatedModel(log);
        long t2 = System.nanoTime();

        StringBuilder out = new StringBuilder();
        out.append("{\n");
        out.append("\"import_s\": ").append((t1 - t0) / 1e9).append(",\n\"model_s\": ").append((t2 - t1) / 1e9).append(",\n");
        out.append("\"n_events\": ").append(log.events.size()).append(", \"n_objects\": ").append(log.objects.size()).append(",\n");

        List<String> acts = new ArrayList<String>(m.activities.activities);
        Collections.sort(acts);
        out.append("\"activities\": [");
        for (int i = 0; i < acts.size(); i++) out.append(i > 0 ? "," : "").append(q(acts.get(i)));
        out.append("],\n");

        out.append("\"edges\": [\n");
        boolean first = true;
        for (ModelEdge e : m.edges.edges) {
            EdgesMeasures em = m.edgesMeasures.get(e);
            if (!first) out.append(",\n");
            first = false;
            out.append("{\"source\": ").append(q(e.sourceActivity)).append(", \"target\": ").append(q(e.targetActivity))
               .append(", \"object_type\": ").append(q(e.objectType.name))
               .append(", \"realizations\": ").append(e.realizations.size())
               .append(", \"event_couples\": ").append(em == null ? -1 : em.eventCouples)
               .append(", \"unique_objects\": ").append(em == null ? -1 : em.uniqueObjects)
               .append(", \"total_objects\": ").append(em == null ? -1 : em.totalObjects).append("}");
        }
        out.append("\n],\n");

        out.append("\"start_activities\": {");
        first = true;
        for (Map.Entry<OcelObjectType, ModelStartActivities> en : m.startActivities.entrySet()) {
            if (!first) out.append(",");
            first = false;
            out.append(q(en.getKey().name)).append(": {");
            boolean f2 = true;
            for (Map.Entry<String, Endpoint> ep : new TreeMap<String, Endpoint>(en.getValue().endpoints).entrySet()) {
                if (!f2) out.append(",");
                f2 = false;
                out.append(q(ep.getKey())).append(": ").append(ep.getValue().numObjects);
            }
            out.append("}");
        }
        out.append("},\n\"end_activities\": {");
        first = true;
        for (Map.Entry<OcelObjectType, ModelEndActivities> en : m.endActivities.entrySet()) {
            if (!first) out.append(",");
            first = false;
            out.append(q(en.getKey().name)).append(": {");
            boolean f2 = true;
            for (Map.Entry<String, Endpoint> ep : new TreeMap<String, Endpoint>(en.getValue().endpoints).entrySet()) {
                if (!f2) out.append(",");
                f2 = false;
                out.append(q(ep.getKey())).append(": ").append(ep.getValue().numObjects);
            }
            out.append("}");
        }
        out.append("}\n}\n");

        Writer w = new OutputStreamWriter(new FileOutputStream(args[1]), "UTF-8");
        w.write(out.toString());
        w.close();
        System.out.println("PROMEXPORT ok edges=" + m.edges.edges.size() + " activities=" + acts.size() + " model_s=" + (t2 - t1) / 1e9);
        System.out.flush();
        System.exit(0);
    }
}
