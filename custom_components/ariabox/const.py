DOMAIN = "ariabox"
# name, address, input register, signed, scale, unit, device class
SENSORS = [
 ("Capacità",30004,True,False,.1,"HP",None),
 ("T0",30005,True,True,.1,"°C","temperature"),
 ("T1",30006,True,True,.1,"°C","temperature"),
 ("T2",30007,True,True,.1,"°C","temperature"),
 ("T2A",30008,True,True,.1,"°C","temperature"),
 ("T2B",30009,True,True,.1,"°C","temperature"),
 ("TA",30010,True,True,.1,"°C","temperature"),
 ("Errore unità interna",30014,False,False,1,None,None),
 ("T3",32005,True,True,.1,"°C","temperature"),
 ("T4",32006,True,True,.1,"°C","temperature"),
 ("Tscarico Comp 1",32007,True,True,.1,"°C","temperature"),
 ("Tsurri scarico",32009,True,True,.1,"°C","temperature"),
 ("Frequenza Comp 1",32002,False,False,1,"Hz","frequency"),
 ("Alta pressione sistema",32012,False,False,.1,"MPa","pressure"),
 ("Bassa pressione sistema",32013,False,False,.1,"MPa","pressure"),
 ("Ritorno olio",32017,False,False,1,None,None),
 ("Sbrinamento",32018,False,False,1,None,None),
 ("Errore unità esterna",32016,False,False,1,None,None),
]

SECOND_SENSORS = [
 ("Tscarico Comp 2",32008,True,True,.1,"°C","temperature"),
 ("Frequenza Comp 2",32003,False,False,1,"Hz","frequency"),
]
