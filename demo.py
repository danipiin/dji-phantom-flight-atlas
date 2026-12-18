"""Deterministic simulated flights. This module never reads local flight data."""
import math

def fixtures():
    routes,telemetry=[],{}
    for i,seconds in enumerate((154,117,84)):
        name=f'FLY00{i+1}'
        points,rows=[],[]
        for t in range(seconds+1):
            u=t/seconds
            phase=math.tau*u
            envelope=math.sin(math.pi*u)**.58
            # Fictitious path around a public park, not a real flight.
            lat=40.41523+i*.00017+.00074*math.sin(phase)
            lon=-3.68354-i*.00014+.00122*(math.cos(phase)-1)
            alt=round((28+4*i)*envelope*(1+.11*math.sin(2*phase)),1)
            points.append([round(lat,7),round(lon,7),alt,t])
            row={'t':t,'alt':alt,'vel':round((4.8+i)*envelope,2),
                 'vertical':round((alt-points[-2][2]) if t else 0.,2),
                 'pitch':round(-11*envelope*math.cos(phase),1),
                 'roll':round(8*envelope*math.sin(phase),1),
                 'yaw':round((phase*180/math.pi+30)%360,1),
                 'pct':round(94-9*i-15*u,1),'volt':round(16.55-.48*u-.08*i,3),
                 'amp':round(11.5*envelope,2),'temp':round(24+7*u,1),
                 'forward':round(350*envelope),'side':round(190*math.sin(phase)*envelope),
                 'turn':round(90*math.cos(phase)*envelope),'throttle':round(220*math.cos(math.pi*u))}
            for cell in range(1,5):row[f'c{cell}']=round(row['volt']/4+(cell-2.5)*.003,3)
            rows.append(row)
        routes.append({'id':f'demo-{i}','logs':name,'seconds':seconds,'points':points})
        telemetry[name]={'rows':rows,'events':[[0,'Despegue simulado'],[seconds,'Aterrizaje simulado']],'source':'Simulación'}
    return {'status':'Modo demo · datos simulados · sin dron conectado','done':True,'percent':100,
            'routes':routes,'errors':[]},telemetry
