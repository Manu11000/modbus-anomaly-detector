<div align="center">

  <img
    src="https://capsule-render.vercel.app/api?type=waving&height=220&color=0:24113F,48:6D4BA8,82:A87BD6,100:F0A9C6&text=Modbus%20Anomaly%20Detector&font=Sacramento&fontColor=FFF7FB&fontSize=48&fontAlignY=38&desc=%E2%9C%A6%20IOT%20%C2%B7%20MODBUS%20%C2%B7%20DETEC%C3%87%C3%83O%20%E2%9C%A6&descSize=14&descAlignY=62&animation=fadeIn"
    width="100%"
    alt="Modbus Anomaly Detector, IOT, Modbus e detecção"
  />

  <img
    src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=500&size=16&duration=3200&pause=1100&color=6D4BA8&center=true&vCenter=true&width=680&height=42&lines=Sensores+congelados%2C+saltos+imposs%C3%ADveis+e+deriva+lenta;Seis+regras+mapeadas+ao+MITRE+ATT%26CK+for+ICS;Dados+fict%C3%ADcios%2C+rodando+na+minha+m%C3%A1quina"
    alt="Sensores congelados, saltos impossíveis e deriva lenta, com seis regras mapeadas ao MITRE ATT&CK for ICS"
  />

  <br/>

  <img src="https://img.shields.io/badge/Python-3.11%2B-2A174D?style=flat&logo=python&logoColor=F0C6DC" alt="Python 3.11+"/>
  <img src="https://img.shields.io/badge/Streamlit-painel-2A174D?style=flat&logo=streamlit&logoColor=F0C6DC" alt="Painel em Streamlit"/>
  <img src="https://img.shields.io/badge/testes-pytest-2A174D?style=flat&logo=pytest&logoColor=F0C6DC" alt="Testes com pytest"/>
  <img src="https://img.shields.io/badge/foco-IOT%20%2F%20ciberseguran%C3%A7a-2A174D?style=flat&logoColor=F0C6DC" alt="Foco em IOT e cibersegurança"/>

</div>

<br/>

## ✦ `01` · sobre o projeto

Eu venho da automação industrial e hoje estudo Sistemas de Informação, então esse projeto junta as duas coisas que eu mais gosto de estudar: sensores e cibersegurança.

Ele analisa as leituras de uma planta simulada (temperatura de um boiler, nível de um tanque e pressão de uma linha, uma leitura por minuto durante 8 horas) e também os comandos de escrita Modbus que chegam ao equipamento. A ideia é simples: o processo físico tem limites. Nível de tanque não passa de 100%, temperatura de boiler não salta 20 °C em um minuto e sensor de verdade não repete o mesmo valor exato por meia hora. Quando a leitura quebra esses limites, alguma coisa está errada, seja falha do sensor ou alguém mexendo onde não devia.

Cada alerta mostra a evidência com números, uma explicação curta e o que eu faria em seguida, porque alerta sem contexto não ajuda ninguém a decidir nada.

<sub>Projeto de estudo. A planta, os sensores e os ataques são fictícios, gerados por script com semente fixa. Os IPs são das faixas de documentação da RFC 5737, que não pertencem a ninguém. Tudo roda local, sem enviar dado para servidor nenhum.</sub>

<!-- Depois de tirar a captura do painel, salve em docs/screenshot.png
     e descomente o bloco abaixo.
<div align="center">
  <img src="docs/screenshot.png" width="92%" alt="Painel futurista do Modbus Anomaly Detector em ameixa, lavanda e rosa blush"/>
</div>
-->

---

## ✦ `02` · o que ele detecta

| Regra | Padrão procurado | MITRE ATT&CK for ICS |
| :--- | :--- | :--- |
| **Sensor congelado** | Mesmo valor exato por muitos minutos (variância zero) | T0856 Spoof Reporting Message |
| **Salto fisicamente impossível** | Variação por minuto acima do limite físico do equipamento | T0832 Manipulation of View |
| **Valor fora da faixa física** | Leitura além do que o processo permite (ex.: nível acima de 100%) | T0856 Spoof Reporting Message |
| **Deriva lenta** | Desvio acumulado e gradual da linha de base, sem salto brusco | T0832 Manipulation of View |
| **Desvio estatístico** | Leituras sustentadas a muitos desvios-padrão do comportamento recente (z-score) | T0856 Spoof Reporting Message |
| **Rajada de escrita Modbus** | Muitos comandos de escrita (funções 6/16) em poucos minutos, da mesma origem | T0855 Unauthorized Command Message |

Nos dados de exemplo eu plantei uma anomalia de cada tipo, e o resultado são exatamente seis alertas, um por regra. A primeira hora, que é só operação normal, não gera alerta nenhum. Esse era um ponto importante para mim: detector que apita para tudo não serve.

---

## ✦ `03` · tecnologias

<div align="center">

<img src="https://skillicons.dev/icons?i=python,vscode,git,github&theme=dark" alt="Python, VS Code, Git e GitHub"/>

<br/><br/>

<img src="https://img.shields.io/badge/Streamlit-interface%20do%20painel-3B2163?style=flat&logo=streamlit&logoColor=F0C6DC" alt="Streamlit"/>
<img src="https://img.shields.io/badge/pandas%20%2B%20Altair-dados%20e%20gr%C3%A1ficos%20interativos-3B2163?style=flat&logo=pandas&logoColor=F0C6DC" alt="pandas"/>
<img src="https://img.shields.io/badge/pytest-19%20testes-3B2163?style=flat&logo=pytest&logoColor=F0C6DC" alt="pytest"/>
<img src="https://img.shields.io/badge/MITRE%20ATT%26CK%20for%20ICS-mapeamento%20das%20regras-3B2163?style=flat&logoColor=F0C6DC" alt="MITRE ATT&CK for ICS"/>
<img src="https://img.shields.io/badge/Modbus%20%2F%20RS--485-contexto%20industrial-3B2163?style=flat&logoColor=F0C6DC" alt="Modbus e RS-485"/>

</div>

---

## ✦ `04` · como rodar

```bash
git clone https://github.com/Manu11000/modbus-anomaly-detector.git
cd modbus-anomaly-detector

python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

O painel abre no navegador já com os dados fictícios de exemplo: 8 horas de planta simulada, leitura a cada minuto, com seis anomalias plantadas para demonstração. Também é possível enviar CSVs próprios pela barra lateral e ajustar a sensibilidade das regras nos controles. Cada sensor tem um gráfico próprio: temperatura em linha, nível em colunas de 10 minutos (coluna acima de 100% fica vermelha) e pressão em linha com pontos, pensada para tocar no celular. Todos são interativos, com os períodos de alerta sombreados, e arrastar em um gráfico seleciona um período que filtra a fila de alertas ao lado.

Para gerar os arquivos de exemplo em disco:

```bash
python scripts/generate_sample_data.py
# cria data/sample_sensor_data.csv e data/sample_modbus_writes.csv
```

Para rodar os testes:

```bash
pip install -r requirements-dev.txt
pytest
```

**Formato dos dados**

```csv
timestamp,sensor,value
2026-12-15T08:00:00,boiler_temp,77.98
2026-12-15T08:00:00,tank_level,85.97
2026-12-15T08:00:00,line_pressure,4.42
```

```csv
timestamp,source_ip,function_code,register,value
2026-12-15T08:30:00,198.51.100.20,6,4001,780
```

Sensores conhecidos: `boiler_temp` (°C), `tank_level` (%) e `line_pressure` (bar), cada um com faixa física, taxa máxima de variação e limiar de deriva próprios.

---

## ✦ `05` · como funciona por dentro

```text
modbus-anomaly-detector/
├── app.py                          # painel em Streamlit (visualização)
├── src/
│   ├── models.py                   # sensores, leituras, escritas e Alert
│   ├── loader.py                   # leitura e validação de CSV/JSON
│   ├── detector.py                 # as 6 regras de detecção
│   ├── generator.py                # planta fictícia com anomalias plantadas
│   └── report.py                   # resumo e relatório em Markdown
├── scripts/
│   └── generate_sample_data.py
├── data/
│   ├── sample_sensor_data.csv      # exemplo gerado
│   └── sample_modbus_writes.csv    # exemplo gerado
└── tests/
    ├── test_detector.py
    └── test_loader.py
```

**Algumas escolhas que fiz no caminho**

- O `src/` usa só a biblioteca padrão do Python. Streamlit e pandas ficam no `app.py`. Assim eu consigo testar as regras sozinhas, sem abrir painel nenhum.
- Cada sensor tem sua faixa física, sua velocidade máxima de variação e seu limiar de deriva. O que é impossível para o boiler pode ser normal em outro equipamento, então isso não podia ser um número único para todos.
- Na regra do z-score, os pontos anômalos não entram na janela de referência. Aprendi isso testando: quando o patamar deslocado entrava na conta, o desvio-padrão inflava e o alerta sumia depois de poucos minutos. O ataque se escondia sozinho.
- Se o desvio estatístico acontece no mesmo sensor e no mesmo período de um alerta físico, eu mostro só o alerta físico. É o mesmo episódio, não faz sentido triar duas vezes.
- Os limiares principais ficam em `DetectionConfig` e aparecem como controles no painel, porque sensibilidade depende muito da planta.

---

## ✦ `06` · limitações e próximos passos

- Os limiares são fixos e a linha de base vem do começo da série. Numa planta de verdade, partida, produção e parada têm comportamentos bem diferentes, e a regra precisaria saber em que regime o processo está.
- A análise é feita sobre o arquivo inteiro. O próximo passo natural é analisar conforme as leituras chegam.
- Quero também ler uma captura Modbus de verdade um dia, com funções, exceções e tempo de resposta, em vez de só o CSV de escritas.

---

## ✦ `07` · o que aprendi

A parte mais interessante foi pensar dos dois lados. Primeiro como quem ataca: congelar a leitura para a supervisão não ver o processo sair do controle, deslocar o valor aos poucos para não disparar alarme, escrever direto no registrador. Depois como quem defende, usando o limite físico do processo como referência.

Também aprendi na prática que regra estatística precisa de cuidado com a própria referência, como contei ali em cima, e que teste bom é o que garante as duas coisas: o ataque dispara e a operação normal fica quieta.

---

<div align="center">

Tecnologia também é troca, colaboração e novas perspectivas. ♡

<br/>

<a href="https://github.com/Manu11000">
  <img src="https://img.shields.io/badge/GitHub-Manu11000-2A174D?style=for-the-badge&logo=github&logoColor=F0C6DC" alt="GitHub"/>
</a>
<a href="https://www.linkedin.com/in/manoela-oliveira-1a471b221/">
  <img src="https://img.shields.io/badge/LinkedIn-Manoela%20Oliveira-2A174D?style=for-the-badge&logo=linkedin&logoColor=F0C6DC" alt="LinkedIn"/>
</a>

<br/><br/>

<sub><code>while (curiosa) { aprender(); construir(); compartilhar(); }</code></sub>

<br/><br/>

<sub>Feito por Manoela Oliveira ✦ Salvador, BA</sub>

</div>

<img
  src="https://capsule-render.vercel.app/api?type=waving&height=110&color=0:F0A9C6,45:A87BD6,100:24113F&section=footer"
  width="100%"
  alt=""
/>
