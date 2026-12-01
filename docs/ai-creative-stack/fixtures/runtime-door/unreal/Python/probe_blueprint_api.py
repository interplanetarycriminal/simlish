"""Measure what the installed editor's Python API can and cannot do to a Blueprint graph.

Run inside the editor, not as a commandlet (asset import asserts without Slate):
  UnrealEditor-Cmd <project> -ExecutePythonScript=<this file> -DoorOut=<dir> -nullrhi -unattended
Add -EnablePlugins=PCG,ControlRig to see which other graph systems expose node and link calls.

Every attempt is made for real and its outcome recorded. Nothing here is assumed from documentation.
"""
import json
import os
import re

import unreal

command_line = unreal.SystemLibrary.get_command_line()
out_dir = re.search(r'-DoorOut="?([^"\s]+)', command_line).group(1)
out_name = "blueprint-python-api-with-plugins.json" if "EnablePlugins" in command_line else "blueprint-python-api.json"
text_file = os.path.join(out_dir, "pyprobe.t3d").replace("\\", "/")
report = {"engine": unreal.SystemLibrary.get_engine_version(), "finished": False, "attempts": [], "surface": {}}


def save():
    with open(os.path.join(out_dir, out_name), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=1)
        handle.write("\n")


def plain(value):
    """Object addresses differ on every run and carry no information."""
    return re.sub(r" \(0x[0-9A-Fa-f]+\)", "", str(value))


def attempt(name, function):
    save()
    try:
        value = function()
        report["attempts"].append({"name": name, "ok": value is not None and value is not False, "result": plain(value)[:200]})
        return value
    except Exception as error:  # the message is the finding
        last = plain(error).strip().splitlines()[-1][:240]
        report["attempts"].append({"name": name, "ok": False, "result": "%s: %s" % (type(error).__name__, last)})
        return None


def own_methods(cls):
    base = set(dir(unreal.Object))
    return sorted(n for n in dir(cls) if not n.startswith("_") and n not in base)


def surface_of(name):
    cls = getattr(unreal, name, None)
    return own_methods(cls) if cls else "not exposed"


names = dir(unreal)
for class_name in ("BlueprintEditorLibrary", "EdGraph", "EdGraphNode", "K2Node_CallFunction", "EdGraphPin", "EdGraphPinType",
                   "EdGraphSchema_K2", "EdGraphUtilities", "SubobjectDataSubsystem"):
    report["surface"][class_name] = surface_of(class_name)
report["surface"]["visible types starting with K2Node"] = [n for n in names if n.startswith("K2Node")]
MUTATOR = re.compile(r"(add|create|spawn|insert)_\w*node|connect_\w*pin|make_link|add_link|(create|make)_\w*connection|add_edge|connect_material")
mutators = {}
for class_name in names:
    cls = getattr(unreal, class_name)
    if isinstance(cls, type):
        try:
            hits = [m for m in own_methods(cls) if MUTATOR.search(m)]
        except Exception:
            continue
        if hits:
            mutators[class_name] = hits
report["surface"]["classes with node or link calls"] = mutators

lib = unreal.BlueprintEditorLibrary
bp = attempt("create a Blueprint asset", lambda: lib.create_blueprint_asset_with_parent("/Game/PyProbe", unreal.Actor))
attempt("add a member variable (double)", lambda: lib.add_member_variable(bp, "P", lib.get_basic_type_by_name("real")))
attempt("add a member variable (int)", lambda: lib.add_member_variable(bp, "DoorState", lib.get_basic_type_by_name("int")))
function_graph = attempt("add a function graph", lambda: lib.add_function_graph(bp, "ApplyPose"))
event_graph = attempt("find the event graph", lambda: lib.find_event_graph(bp))


def add_component():
    subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    handles = subsystem.k2_gather_subobject_data_for_blueprint(bp)
    params = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.StaticMeshComponent, blueprint_context=bp)
    handle, reason = subsystem.add_new_subobject(params)
    if not unreal.SubobjectDataBlueprintFunctionLibrary.is_handle_valid(handle):
        raise RuntimeError(str(reason))
    return "component added"


def load_node_class():
    cls = unreal.load_object(None, "/Script/BlueprintGraph.K2Node_CallFunction")
    if cls is None:
        raise RuntimeError("class object not found")
    return cls


attempt("add a component to the Blueprint", add_component)
attempt("implement an interface", lambda: lib.implement_interface(bp, unreal.DoorControl))
attempt("read EdGraph.nodes", lambda: event_graph.get_editor_property("nodes"))
attempt("read EdGraph.schema", lambda: event_graph.get_editor_property("schema"))
attempt("add an event override node", lambda: lib.add_event(bp, "ReceiveTick"))
attempt("name the node type unreal.K2Node_CallFunction", lambda: unreal.K2Node_CallFunction)
node_class = attempt("load the node class by path instead", load_node_class)
node = attempt("construct that node inside the graph", lambda: unreal.new_object(node_class, outer=event_graph)) if node_class else None
if node is not None:
    attempt("read the node's function_reference", lambda: node.get_editor_property("function_reference"))
    attempt("set the node's function_reference", lambda: node.set_editor_property("function_reference", unreal.MemberReference()) or "set")
    attempt("read the node's pins", lambda: node.get_editor_property("pins"))
    attempt("allocate default pins", lambda: node.allocate_default_pins())
    attempt("call AllocateDefaultPins by name", lambda: node.call_method("AllocateDefaultPins"))
    attempt("add the node to the graph", lambda: event_graph.add_node(node))
    attempt("call AddNode by name", lambda: event_graph.call_method("AddNode", (node,)))
    attempt("find a pin on the node", lambda: node.find_pin("execute"))
    attempt("connect two pins through the schema", lambda: unreal.EdGraphSchema_K2.try_create_connection(None, None))


def export_text():
    task = unreal.AssetExportTask()
    task.set_editor_property("object", bp)
    task.set_editor_property("filename", text_file)
    task.set_editor_property("automated", True)
    task.set_editor_property("prompt", False)
    task.set_editor_property("replace_identical", True)
    if not unreal.Exporter.run_asset_export_task(task):
        raise RuntimeError("no exporter wrote the Blueprint")
    text = open(text_file, encoding="utf-8", errors="replace").read()
    listed = len(re.findall(r"^\s*Nodes\(\d+\)=", text, re.M))
    return "exported %d characters, graph node lists hold %d entries" % (len(text), listed)


def import_text():
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", text_file)
    task.set_editor_property("destination_path", "/Game/Imported")
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    found = task.get_editor_property("imported_object_paths")
    if not found:
        raise RuntimeError("no factory imported the exported text")
    return found


attempt("compile the Blueprint", lambda: (lib.compile_blueprint(bp), "compiled")[1])
attempt("export the Blueprint as text (read only)", export_text)
attempt("import that text back as a Blueprint", import_text)
attempt("paste nodes from clipboard text", lambda: unreal.EdGraphUtilities.import_nodes_from_text(event_graph, ""))
attempt("call a C++ function library of the project", lambda: "DoorLabLibrary." + own_methods(unreal.DoorLabLibrary)[0])

if os.path.exists(text_file):
    os.remove(text_file)
report["finished"] = True
save()
unreal.log("DoorLab python probe finished")
