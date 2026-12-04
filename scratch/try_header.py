from pathlib import Path

from pipeline.hl7_parser import msh_field, segment_message

for path in sorted(Path("sample_messages").glob("*.hl7")):
    header = segment_message(path.read_text(encoding="utf-8")).header
    print(path.name, header.trigger_event, header.control_id, header.message_datetime)

message = segment_message(Path("sample_messages/01_s12_new.hl7").read_text(encoding="utf-8"))
print(message.encoding)
print(message.header)

custom = "MSH#*~\\&#EPIC#CITYCLINIC#PIPELINE#HUB#20260405103000+0600##SIU*S12*SIU_S12#MSG00999#P#2.5.1"
custom_header = segment_message(custom).header
print(custom_header.message_code, custom_header.trigger_event, custom_header.control_id)

msh = message.segments["MSH"][0]
print(msh_field(msh, 9), msh_field(msh, 8), msh_field(msh, 30))

bad_messages = [
    "MSH|^~",
    "MSH|^^\\&|EPIC",
    "MSH|^~\\&|EPIC|CITYCLINIC|PIPELINE|HUB|20260405103000+0600||SIU^S12^SIU_S12",
    "MSH|^~\\&|EPIC|CITYCLINIC|PIPELINE|HUB|||SIU|MSG1",
]
for bad in bad_messages:
    try:
        segment_message(bad)
    except ValueError as error:
        print(f"ValueError: {error}")
