from sqlalchemy.orm import Session
from models import *


def seed_demo(db: Session):
    if db.query(Customer).first(): return
    customers=[
      ("C-1042","Priya Sharma","PS","priya.sharma@example.com","+1 (415) 555-0142","San Francisco, CA","Premium","Mar 2024","March 12, 2024","Medium","terracotta",3),
      ("C-1038","Marcus Chen","MC","marcus.chen@example.com","+1 (650) 555-0188","Palo Alto, CA","Regular","Aug 2023","August 8, 2023","Low","gold",1),
      ("C-1029","Elena Rivera","ER","elena.rivera@example.com","+1 (510) 555-0116","Oakland, CA","Premium","Nov 2023","November 19, 2023","High","sage",4),
      ("C-1017","Daniel Kim","DK","daniel.kim@example.com","+1 (408) 555-0194","San Jose, CA","Regular","Jan 2024","January 21, 2024","Low","chocolate",0),
      ("C-1008","Amina Okafor","AO","amina.okafor@example.com","+1 (206) 555-0131","Seattle, WA","Premium","Jun 2023","June 4, 2023","Medium","peach",2),
    ]
    for c in customers:
      db.add(Customer(id=c[0],name=c[1],initials=c[2],email=c[3],phone=c[4],location=c[5],segment=c[6],joined=c[7],registration_date=c[8],risk=c[9],avatar_tone=c[10],previous_complaints=c[11]))
    orders=[
      ("ORD-88213","C-1042","May 18, 2026","May 20, 2026",248.0,"Delayed","Paid","None","Requested","Wireless headphones|Travel case","UPS 1Z82 4A26 9912"),
      ("ORD-88192","C-1042","Apr 29, 2026","May 2, 2026",96.0,"Delivered","Paid","None","None","USB-C hub","FedEx 7812 4401"),
      ("ORD-88074","C-1038","May 16, 2026","May 21, 2026",184.0,"In Transit","Paid","None","Shipped","Mechanical keyboard","USPS 9400 1208"),
      ("ORD-87921","C-1029","May 12, 2026","May 16, 2026",420.0,"Refunded","Refunded","Completed","None","Espresso machine","UPS 1Z22 9941"),
    ]
    for o in orders:
      db.add(Order(id=o[0],customer_id=o[1],date=o[2],expected_delivery=o[3],total=o[4],status=o[5],payment_status=o[6],refund_status=o[7],replacement_status=o[8],items=o[9],tracking=o[10]))
    tickets=[
      ("TKT-5001","C-1042","ORD-88213","Delivery Delay","Laptop delivery missed the promised Monday date.","High","Maya Lopez","Logistics","May 20, 2026 · 10:18 AM","Open"),
      ("TKT-5003","C-1038","ORD-88074","Tracking","Replacement tracking number not visible.","Medium","Maya Lopez","Customer Care","May 18, 2026 · 11:02 AM","In Progress"),
    ]
    for t in tickets:
      db.add(Ticket(id=t[0],customer_id=t[1],order_id=t[2],category=t[3],description=t[4],priority=t[5],employee=t[6],department=t[7],created=t[8],status=t[9]))
    db.add(Message(id="MSG-1",ticket_id="TKT-5001",sender="customer",text="My laptop was supposed to arrive on Monday. It is now delayed.",time="10:32 AM"))
    db.add(Message(id="MSG-2",ticket_id="TKT-5001",sender="agent",text="I have linked this conversation to ORD-88213.",time="10:33 AM"))
    db.add(Commitment(id="COM-241",customer_id="C-1042",order_id="ORD-88213",ticket_id="TKT-5001",promise="Deliver the laptop and confirm arrival by 6:00 PM",owner="Dev Patel",department="Logistics",deadline="May 21, 2026 · 6:00 PM",status="Pending",evidence_status="Not Checked",evidence="No synthetic business record checked yet.",created_at="May 20, 2026 · 10:42 AM",history="[\"Created as Pending by Maya Patel\"]"))
    db.add(Memory(id="MEM-0871",customer_id="C-1029",issue="Late delivery on same carrier",category="Delivery Delay",action="Next-day delivery promise",department="Logistics",resolution_method="Repeat carrier promise",outcome="Failed",relevance=92,lesson="Avoid repeating a next-day promise when the carrier has an open delay pattern.",date="Apr 28, 2026"))
    db.add(Memory(id="MEM-0764",customer_id="C-1042",issue="Delayed premium-order shipment",category="Delivery Delay",action="Replacement from another warehouse",department="Logistics",resolution_method="Cross-warehouse replacement",outcome="Successful",relevance=81,lesson="A cross-warehouse replacement resolved the complaint faster than another carrier promise.",date="Mar 14, 2026"))
    db.add(Lesson(id="LES-001",title="Do not repeat an active carrier promise",observation="Failed synthetic cases show repeated carrier promises are ineffective.",supporting_memory_ids='["MEM-0871","MEM-0764"]',pattern="Mixed",improvement="Use a cross-warehouse replacement after evidence confirms delay.",created="May 20, 2026"))
    db.add(Activity(id="ACT-1",title="Demo workspace initialized",detail="Synthetic records are available.",time="Just now",tone="gold"))
    db.add(Notification(id="NOT-1",title="Synthetic demo ready",detail="No real customer or business action has occurred.",time="Just now",unread=True))
    db.commit()
