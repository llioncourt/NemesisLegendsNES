"""Seletores gráficos de atores e objetos-filhos das sete tabelas de Gradius II."""
LABELS={0x0a:"Canhão que recolhe o cano",0x15:"Emissor da zona solar",0x17:"Gerador de naves da zona solar",
        0x19:"Emissor sobre a superfície solar",0x1b:"Inimigo que se aproxima da nave",0x1c:"Erupção solar",
        0x1d:"Dragão solar segmentado",0x3b:"Ave de fogo",0x20:"Inimigo articulado",0x22:"Inimigo que alterna duas animações",
        0x23:"Inimigo com dois segmentos",0x25:"Estrutura móvel da fase 2",0x28:"Abertura e emissão de projéteis",
        0x29:"Chefe da segunda fase",0x2d:"Emissor da zona dos cristais",0x30:"Chefe da zona dos cristais",
        0x33:"Barreira móvel de cristal",0x35:"Cristal que se fragmenta",0x36:"Moai de cenário",0x38:"Chefe dos moais",
        0x39:"Gerador de inimigos dos moais",0x54:"Chefe com torres",0x57:"Formação anterior aos chefes",
        0x58:"Chefe anelar",0x5a:"Esfera com tentáculos",0x68:"Cérebro",0x69:"Big Core",0x40:"Cápsula",
        0x5b:"Gerador da fortaleza",0x5c:"Blocos móveis da fortaleza",0x5d:"Parede destrutível da fortaleza",
        0x5e:"Inimigo que se solta do cenário",0x5f:"Estruturas móveis da fortaleza",0x60:"Torre que lança projéteis",
        0x62:"Nave da fortaleza",0x78:"Chefe da fortaleza",0x6b:"Gerador de inimigos da sétima fase",0x6e:"Inimigo que se divide",
        0x70:"Construção da passagem",0x71:"Parede móvel da sétima fase",0x74:"Chefe da última fase"}

def add(d):
    s,t,f=d.stage,d.actor,d.flag;expect=d.expect;imm=d.imm;arg=d.arg
    show=d.sprites;cy=d.cycle
    if t==0x0a:
        ink=(imm(0xb2fa,0xa0) if f&4 else imm(0xb2f1,0xa0))|(0 if f&1 else imm(0xb303,0x09))
        cy("Movimento do cano",imm(0xb315,0xa0),ink,[0xb2ec,0xb315,0xb317])
        show("Cano na primeira posição",[imm(0xb321)],ink,[0xb31a,0xb323])
    elif t==0x15:
        table=arg(0x80f6);slot=f&imm(0x80f3,0x29)
        show("Abertura antes do disparo",[d.byte(table+slot)],imm(0x80d2),[0x80e6,0x80f6,0x80f9],extra={"table_file":d.off(table+slot)})
        expect(0x8113,"a0 16 4c 8f ac");cy("Objeto emitido",imm(0x8190,0xa0),imm(0x8195),[0x8113,0x812f,0x8190],0x16)
    elif t==0x17:
        expect(0x81e7,"a0 05 20 8f ac");expect(0x81f6,"a9 02 90 02 a9 03 99 de 06")
        cy("Naves lançadas em série",imm(0xb104,0xa0),imm(0xb0c3),[0x81e7,0x81f6,0xb0ba,0xb0fb],5)
    elif t==0x19:
        show("Abertura do emissor",[imm(0x829f if f&1 else 0x82a3)],imm(0x828c),[0x829b,0x82a5])
        expect(0x82ba,"a0 1a 4c 8f ac");cy("Filho lançado pela abertura",imm(0x8244,0xa0),imm(0x8246),[0x82ba,0x82ce,0x831f,0x8244],0x1a)
    elif t==0x1b:
        for name,pc in (("Aproximação",0x8385),("Ataque",0x8190)):
            cy(name,imm(pc,0xa0),imm(0x8195),[0x837b,pc])
    elif t==0x1d:
        base=imm(0x8580,0x69);n=imm(0x857d,0x29)+1
        show("Cabeça em oito direções",range(base,base+n),imm(0x8569),[0x841c,0x8569,0x8575,0x8582])
        show("Peça com desenho fixo",[imm(0x856e)],imm(0x8569),[0x842d,0x843e,0x856e,0x8582])
    elif t==0x3b:
        d.reuse("ave-de-fogo",lambda a:a["role"]=="boss.bird.background","Asas, cabeça e patas",[0x87f0,0x8c3d])
        first=imm(0x803c,0x69);show("Projéteis de oito orientações",range(first,first+imm(0x8039,0x29)+1),imm(0x8031),[0x893d,0x8007,0x8036,0x803e],shown_by=0x3c)
    elif t==0x20:
        head=imm(0x8295,0x69);n=imm(0x8292,0x29)+1
        for ink in (imm(0x81b9),imm(0x81b9)|imm(0x81dc,0x09)):
            show("Cabeça orientada",range(head,head+n),ink,[0x802d,0x81b7,0x81d9,0x828a])
        for ink in (imm(0x81a8),imm(0x81af)):
            show("Segmento do corpo",[imm(0x8283)],ink,[0x80ba,0x81a8,0x8283])
    elif t==0x22:
        for pc,name in ((0x83ef,"Ciclo inicial"),(0x83f8,"Ciclo a partir do quarto estado")):
            cy(name,imm(pc,0xa0),imm(0x83c9),[0x83c9,0x83ef,0x83fa])
    elif t==0x23:
        show("Cabeça e peças do corpo",[imm(0x860a),imm(0x8611)],imm(0x8504),[0x8504,0x80ba,0x860a])
    elif t==0x28:
        first=imm(0x8a7b if f&1 else 0x8a77);n=imm(0x8a69)+1
        show("Abertura até o disparo",range(first,first+n),imm(0x8a5f),[0x8a77,0x8a80,0x8a8a,0x8a8f],
             ticks=[imm(0x8a80),imm(0x8a8a),1],loop=False)
    elif t==0x29:
        show("Peça exposta na destruição",[imm(0x8db5)],imm(0x8c10),[0x8c0b,0x8db0,0x8db7])
    elif t==0x2d:
        expect(0x901f,"a0 2e 20 8f ac")
        show("Projétil emitido",[imm(0x90a7)],imm(0x90a2),[0x901f,0x90a2,0x90a9],shown_by=0x2e)
    elif t==0x30:
        expect(0x9b74,"a0 2f 20 8f ac");table=arg(0x9a5c)
        show("Segmentos do chefe conforme a direção",d.data(table,(imm(0x9a57,0x29)+1)//4),imm(0x97bf),
             [0x9b74,0x978e,0x9a53,0x9a5f],shown_by=0x2f,extra={"table":d.span(table,16)})
        show("Projétil do chefe",[imm(0x9adc)],imm(0x9ad7),[0x9c57,0x9acd,0x9ade],shown_by=0x31)
    elif t==0x35:
        show("Cristal inteiro",[imm(0x95d9)],imm(0x93e6),[0x95d9,0x95ea,0x93e6])
        count=imm(0x96a5);table=arg(0x96e0)
        show("Seis estilhaços solicitados",d.data(table,count+1),imm(0x93e6),[0x96a5,0x96a9,0x96cc,0x96e3,0x96f9],shown_by=0x34,extra={"table":d.span(table,count+1)})
    elif t==0x36:
        expect(0x8163,"a0 37 20 8f ac")
        for pc in (0x88e3,0x88e7):
            show("Aro lançado pelo moai",[imm(0x887b)],imm(pc),[0x8163,0x8878,0x887f,0x88db],shown_by=0x37)
    elif t==0x38:
        expect(0x8a39,"a0 2c 20 8f ac")
        for rec in (imm(0x887b),imm(0x8872)):
            show("Projétil criado pelo chefe",[rec],imm(0x8882),[0x8a39,0x8867,0x887f],shown_by=0x2c)
    elif t==0x39:
        expect(0x8cb6,"a0 3a 20 8f ac")
        for pc in (0x8c07,0x8c0b):
            z=imm(pc);show("Atirador gerado e cano aberto",[z,z+1],imm(0x8bde),[0x8cb6,0x8bde,0x8c01,0x8c21],shown_by=0x3a)
    elif t in (0x54,0x58,0x5a,0x68,0x69):
        page=int(d.layout.seq[d.page])
        assert page=={0x69:1,0x68:2,0x54:3,0x5a:4,0x58:5}[t]
        d.reuse("chefes-de-fundo",lambda a:a["role"]=="boss.static.background" and a["details"]["native_page"]==page,
                "Corpo do chefe na página do encontro",[d.state["init_cpu"]])
        if t==0x69:
            expect(0x894f,"a0 6a 20 8f ac")
            show("Laser disparado pelo Big Core",[imm(0x8292)],imm(0x8297),[0x894f,0x8271,0x8292],shown_by=0x6a)
    elif t in (0x57,0x5b):
        pc=0x8582 if s==5 else 0x8201;expect(pc,"a0 0f 20 8f ac")
        z=imm(0xba27,0x69);n=imm(0xba23,0xc9);ink=imm(0xba06,0xa0) if f&8 else imm(0xb9fd,0xa0)
        show("Formação do inimigo lançado",range(z,z+n),ink,[pc,0xb9fd,0xba1b,0xba27],ticks=imm(0xba1b),loop=False,shown_by=0x0f)
    elif t==0x40:
        cy("Alternância da cápsula",imm(0xae00,0xa0),imm(0xadd7 if f&1 else 0xaddb),[0xadcb,0xaddd,0xae00])
    elif t==0x5e:
        ink=imm(0x853d if f&1 else 0x8539)
        show("Desprendimento",[imm(0x8542)],ink,[0x8526,0x8535,0x8544])
        cy("Voo após se soltar",imm(0x8586,0xa0),ink,[0x8542,0x8582,0x8588])
    elif t==0x60:
        show("Torre após detectar a nave",[imm(0x8df3 if f&1 else 0x8def)],0,[0x8dc5,0x8de6,0x8df5])
        expect(0x8e14,"a0 61 20 8f ac");show("Projétil emitido",[imm(0x8e35)],0,[0x8e14,0x8e35],shown_by=0x61)
    elif t==0x62:
        show("Nave que chega pela lateral",[imm(0x90ba)],imm(0x90bf),[0x9098,0x90a7,0x90bc])
    elif t==0x6b:
        expect(0x801e,"a0 6c 4c 8f ac");z=imm(0x805c,0x69);n=imm(0x8067,0xc9);ink=imm(0x8041 if f&1 else 0x803d)
        show("Primeiros passos do filho",range(z,z+n),ink,[0x801e,0x8034,0x805c,0x8067],ticks=imm(0x8053),loop=False,shown_by=0x6c)
        show("Transformação",[imm(0x80a6)],imm(0x80ab),[0x801e,0x8099,0x80a6],shown_by=0x6c)
        cy("Voo depois da transformação",imm(0x80c7,0xa0),imm(0x80ab),[0x801e,0x80ba,0x80c7],0x6c)
    elif t==0x6e:
        for pc in (0x81fd,0x820d):
            cy("Corpo e oscilação de cor",imm(0x8166,0xa0),imm(pc,0xa0),[0x8143,0x8166,0x81fd])
        for pc in (0x826d,0x8271):
            cy("Partes lançadas",imm(0x8263,0xa0),imm(pc),[0x8221,0x8242,0x8263,0x8273],0x6f)
    elif t==0x74:
        for colour in (imm(0x82e3,0x09),imm(0x82e3,0x09)|1):
            show("Peça emitida",[imm(0x82ac)],colour,[0x8de6,0x82ac,0x82e1],shown_by=0x76)

