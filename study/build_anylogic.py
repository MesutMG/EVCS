"""Build the road-free AnyLogic project from the shared Java study and the visual model."""

import re
from pathlib import Path
from xml.dom import minidom

ROOT = Path(__file__).resolve().parents[1]


def children(node, tag):
    return [child for child in node.childNodes if child.nodeName == tag]


def one(node, tag):
    return children(node, tag)[0]


def set_text(node, value, cdata=False):
    for child in list(node.childNodes):
        node.removeChild(child)
    factory = node.ownerDocument.createCDATASection if cdata else node.ownerDocument.createTextNode
    node.appendChild(factory(str(value)))


def field(node, tag, value, cdata=False):
    set_text(one(node, tag), value, cdata)


def append(node, tag, value=None, cdata=False):
    child = node.ownerDocument.createElement(tag)
    node.appendChild(child)
    if value is not None:
        set_text(child, value, cdata)
    return child


def clear(node):
    for child in list(node.childNodes):
        node.removeChild(child)


def build():
    doc = minidom.parse(str(ROOT / "EVCS.alp"))
    model = one(doc.documentElement, "Model")
    field(model, "Name", "EVCS_Study", True)
    field(model, "JavaPackageName", "evcs_study", True)
    for tag in ("OptionLists", "RequiredLibraryReference", "ModelResources", "RunConfiguration", "Folders"):
        for node in children(model, tag):
            model.removeChild(node)

    classes = one(model, "ActiveObjectClasses")
    main, *other_classes = children(classes, "ActiveObjectClass")
    for node in other_classes:
        classes.removeChild(node)
    for tag in ("TrafficLight", "Connectors", "EmbeddedObjects"):
        main.removeChild(one(main, tag))
    field(main, "StartupCode", "initializeStudy();", True)
    variables = one(main, "Variables")
    template = children(variables, "Variable")[0].cloneNode(True)
    queue_capacity = next(node for node in children(variables, "Variable")
                          if one(node, "Name").firstChild.data == "queueCapacity")
    queue_capacity = queue_capacity.cloneNode(True)
    clear(variables)
    variables.appendChild(queue_capacity)
    field(queue_capacity, "X", 40)
    field(queue_capacity, "Y", -130)
    new_id = iter(range(1796600000000, 1796600000100))
    for index, (name, kind, default) in enumerate((
        ("studySeed", "long", "new java.util.Random(3081).nextLong()"),
        ("acPower", "double", "9.0"),
        ("dcPower", "double", "15.0"),
    )):
        parameter = queue_capacity.cloneNode(True)
        field(parameter, "Id", next(new_id))
        field(parameter, "Name", name, True)
        field(parameter, "X", 210 + 150 * index)
        props = one(parameter, "Properties")
        field(props, "Type", kind, True)
        field(one(props, "DefaultValue"), "Code", default, True)
        field(one(props, "ParameterEditor"), "Id", next(new_id))
        variables.appendChild(parameter)
    for index, (name, kind, default) in enumerate((
        ("studyTick", "java.util.function.DoubleConsumer", "null"),
        ("baseResults", "String", '""'),
        ("alternativeResults", "String", '""'),
    )):
        variable = template.cloneNode(True)
        field(variable, "Id", next(new_id))
        field(variable, "Name", name, True)
        field(variable, "X", 40 + index * 170)
        field(variable, "Y", -90)
        properties = one(variable, "Properties")
        field(properties, "Type", kind, True)
        field(one(properties, "InitialValue"), "Code", default, True)
        variables.appendChild(variable)

    event_container = one(main, "Events")
    event = next(node for node in children(event_container, "Event")
                 if one(node, "Name").firstChild.data == "hourlyUpdate").cloneNode(True)
    clear(event_container)
    event_container.appendChild(event)
    field(event, "Name", "updateStudy", True)
    field(event, "X", 40)
    field(event, "Y", -45)
    field(event, "Action", "if (studyTick != null) studyTick.accept(Math.min(4320.0, time(MINUTE)));", True)

    functions = one(main, "Functions")
    initialize = next(node for node in children(functions, "Function")
                      if one(node, "Name").firstChild.data == "openDispatchIfAvailable").cloneNode(True)
    clear(functions)
    functions.appendChild(initialize)
    field(initialize, "Name", "initializeStudy", True)
    field(initialize, "X", 210)
    field(initialize, "Y", -45)
    java = (ROOT / "study/StationStudy.java").read_text(encoding="utf-8")
    java = java.replace("public final class StationStudy", "final class StationStudy", 1)
    field(initialize, "Body", java + """
var demand = StationStudy.generate(studySeed);
var base = new StationStudy.Model(false, queueCapacity, demand, acPower, dcPower);
var alternative = new StationStudy.Model(true, queueCapacity, demand, acPower, dcPower);
studyTick = minute -> {
    base.advance(minute);
    alternative.advance(minute);
    baseResults = base.summary();
    alternativeResults = alternative.summary();
    if (minute == StationStudy.HORIZON) {
        traceln("seed,design," + StationStudy.HEADERS);
        traceln(StationStudy.csvRow(studySeed, "Base", base.metrics()));
        traceln(StationStudy.csvRow(studySeed, "Alternative", alternative.metrics()));
    }
};
studyTick.accept(0.0);""", True)

    presentation = one(one(one(main, "Presentation"), "Level"), "Presentation")
    text_template = next(node for node in children(presentation, "Text")
                         if one(node, "Name").firstChild.data == "currentQueueLengthValue")
    clear(presentation)

    def label(name, x, y, size, content, code=None):
        node = text_template.cloneNode(True)
        field(node, "Id", next(new_id))
        field(node, "Name", name, True)
        field(node, "X", x)
        field(node, "Y", y)
        field(node, "Text", content, True)
        field(one(node, "Font"), "Size", size)
        if code is None:
            node.removeChild(one(node, "TextCode"))
        else:
            field(node, "TextCode", code, True)
        presentation.appendChild(node)

    label("studyTitle", 35, 30, 28, "EV charging station | 72-hour study")
    label("clock", 35, 84, 14, "", 'String.format("Hour %.1f / 72   |   Waiting spaces %d   |   AC %.1f kW   |   DC %.1f kW", Math.min(72, time(HOUR)), queueCapacity, acPower, dcPower)')
    label("baseTitle", 35, 144, 20, "Base | 4 AC, 2 DC")
    label("basePolicy", 35, 179, 14, "One shared FIFO queue")
    label("baseOutput", 35, 226, 15, "", "baseResults")
    label("alternativeTitle", 520, 144, 20, "Alternative | 2 AC, 4 DC")
    label("alternativePolicy", 520, 179, 14, "Separate AC and DC FIFO queues")
    label("alternativeOutput", 520, 226, 15, "", "alternativeResults")

    experiment = one(one(model, "Experiments"), "SimulationExperiment")
    params = one(experiment, "Parameters")
    clear(params)
    for name in ("studySeed", "queueCapacity", "acPower", "dcPower"):
        append(append(params, "Parameter"), "ParameterName", name, True)
    props = one(experiment, "PresentationProperties")
    field(props, "ExecutionMode", "virtualTime", True)
    field(props, "Title", "EVCS | 72-hour study", True)
    model_time = one(experiment, "ModelTimeProperties")
    # Leave one extra second so the display tick at exactly 72 hours executes.
    final_minutes = 4320 + 1 / 60
    initial = int(one(model_time, "InitialDate").firstChild.data)
    field(model_time, "FinalDate", initial + 259201000, True)
    field(model_time, "FinalTime", final_minutes, True)

    xml = doc.toxml(encoding="UTF-8").decode()
    xml = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", xml)
    (ROOT / "EVCS_Study.alp").write_text(xml + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
