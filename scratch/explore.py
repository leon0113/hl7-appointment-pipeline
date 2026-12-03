segments = [
    r"MSH|^~\&|EPIC|CITYCLINIC|PIPELINE|HUB|20260315093000+0600||SIU^S12^SIU_S12|MSG00001|P|2.5.1",
    "SCH|APT1001^EPIC|APT1001^EPIC|||||ROUTINE^Routine visit|FOLLOWUP|30|MIN|^^30^20260320100000+0600^20260320103000+0600||||||||||||||Booked",
    "PID|1||P12345^^^CITYCLINIC^MR~9876543210^^^NID^NI||Rahman^Ayesha^K||19880412|F",
    "RGS|1",
    "AIS|1||CONSULT^Consultation|20260320100000+0600|||30|MIN",
    "AIL|1||CARDIO^201^^CITYCLINIC",
    "AIP|1||DR001^Hossain^Kamal|ATTENDING",
]
raw = "\r".join(segments)

lines = raw.split("\r")
# print(len(lines))

msh = lines[0].split("|")
# print(msh[0])

sch = lines[1].split("|")
# print(len(sch) - 1, sch[9], sch[10], sch[11].split("^")[3], sch[25])


ais = lines[4].split("|")
# print(ais[4], ais[7], ais[8])

ail = lines[5].split("|")
# print(ail[3].split("^")[0])

aip = lines[6].split("|")
print(aip[3].split("^"), aip[4])