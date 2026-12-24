(() => {
  'use strict';
  const rewardItems={"top":[{"index":63,"name":"Куртка · Кубики","colors":["#a788ed","#51407d","#e4d7ff"],"style":1,"reward":600,"goal":"Кварталы · 150 очков"},{"index":64,"name":"Куртка · Техно","colors":["#4ba9ce","#20536b","#b6ecff"],"style":0,"reward":601,"goal":"Кварталы · 400 очков"},{"index":65,"name":"Куртка · Архитектор","colors":["#f5ba4a","#815b23","#fff0ad"],"style":4,"reward":602,"goal":"Кварталы · 900 очков"},{"index":66,"name":"Куртка · Разведчик","colors":["#9cb575","#4e6432","#e1efb8"],"style":1,"reward":603,"goal":"Сапёр · 20 очков"},{"index":67,"name":"Куртка · Сигнал","colors":["#dc884c","#793e24","#ffddaa"],"style":0,"reward":604,"goal":"Сапёр · 50 очков"},{"index":68,"name":"Куртка · Эксперт","colors":["#c8d6df","#596a79","#faffff"],"style":4,"reward":605,"goal":"Сапёр · 88 очков"},{"index":69,"name":"Куртка · Ягоды","colors":["#e16783","#813049","#ffd0df"],"style":1,"reward":606,"goal":"Змейка · 30 очков"},{"index":70,"name":"Куртка · Тайга","colors":["#35ad85","#1b5b4b","#acf0d4"],"style":0,"reward":607,"goal":"Змейка · 80 очков"},{"index":71,"name":"Куртка · Питон","colors":["#257585","#143f54","#73e4e6"],"style":4,"reward":608,"goal":"Змейка · 150 очков"},{"index":72,"name":"Куртка · Кадет","colors":["#6685bd","#334865","#c5dcff"],"style":1,"reward":609,"goal":"Бронепост · 200 очков"},{"index":73,"name":"Куртка · Патруль","colors":["#887ea1","#484156","#e5daf5"],"style":0,"reward":610,"goal":"Бронепост · 500 очков"},{"index":74,"name":"Куртка · Командир","colors":["#c1a04e","#6a5421","#fff0ad"],"style":4,"reward":611,"goal":"Бронепост · 800 очков"}],"pants":[{"index":10,"name":"Брюки · Кубики","colors":["#a788ed","#51407d","#e4d7ff"],"style":2,"reward":600,"goal":"Кварталы · 150 очков"},{"index":11,"name":"Брюки · Техно","colors":["#4ba9ce","#20536b","#b6ecff"],"style":3,"reward":601,"goal":"Кварталы · 400 очков"},{"index":12,"name":"Юбка · Архитектор","colors":["#f5ba4a","#815b23","#fff0ad"],"style":8,"reward":602,"goal":"Кварталы · 900 очков"},{"index":13,"name":"Брюки · Разведчик","colors":["#9cb575","#4e6432","#e1efb8"],"style":2,"reward":603,"goal":"Сапёр · 20 очков"},{"index":14,"name":"Брюки · Сигнал","colors":["#dc884c","#793e24","#ffddaa"],"style":3,"reward":604,"goal":"Сапёр · 50 очков"},{"index":15,"name":"Юбка · Эксперт","colors":["#c8d6df","#596a79","#faffff"],"style":8,"reward":605,"goal":"Сапёр · 88 очков"},{"index":16,"name":"Брюки · Ягоды","colors":["#e16783","#813049","#ffd0df"],"style":2,"reward":606,"goal":"Змейка · 30 очков"},{"index":17,"name":"Брюки · Тайга","colors":["#35ad85","#1b5b4b","#acf0d4"],"style":3,"reward":607,"goal":"Змейка · 80 очков"},{"index":18,"name":"Юбка · Питон","colors":["#257585","#143f54","#73e4e6"],"style":8,"reward":608,"goal":"Змейка · 150 очков"},{"index":19,"name":"Брюки · Кадет","colors":["#6685bd","#334865","#c5dcff"],"style":2,"reward":609,"goal":"Бронепост · 200 очков"},{"index":20,"name":"Брюки · Патруль","colors":["#887ea1","#484156","#e5daf5"],"style":3,"reward":610,"goal":"Бронепост · 500 очков"},{"index":21,"name":"Юбка · Командир","colors":["#c1a04e","#6a5421","#fff0ad"],"style":8,"reward":611,"goal":"Бронепост · 800 очков"}],"shoes":[{"index":11,"name":"Ботинки · Кубики","colors":["#a788ed","#51407d","#e4d7ff"],"style":0,"reward":600,"goal":"Кварталы · 150 очков"},{"index":12,"name":"Ботинки · Техно","colors":["#4ba9ce","#20536b","#b6ecff"],"style":10,"reward":601,"goal":"Кварталы · 400 очков"},{"index":13,"name":"Ботинки · Архитектор","colors":["#f5ba4a","#815b23","#fff0ad"],"style":9,"reward":602,"goal":"Кварталы · 900 очков"},{"index":14,"name":"Ботинки · Разведчик","colors":["#9cb575","#4e6432","#e1efb8"],"style":0,"reward":603,"goal":"Сапёр · 20 очков"},{"index":15,"name":"Ботинки · Сигнал","colors":["#dc884c","#793e24","#ffddaa"],"style":10,"reward":604,"goal":"Сапёр · 50 очков"},{"index":16,"name":"Ботинки · Эксперт","colors":["#c8d6df","#596a79","#faffff"],"style":9,"reward":605,"goal":"Сапёр · 88 очков"},{"index":17,"name":"Ботинки · Ягоды","colors":["#e16783","#813049","#ffd0df"],"style":0,"reward":606,"goal":"Змейка · 30 очков"},{"index":18,"name":"Ботинки · Тайга","colors":["#35ad85","#1b5b4b","#acf0d4"],"style":10,"reward":607,"goal":"Змейка · 80 очков"},{"index":19,"name":"Ботинки · Питон","colors":["#257585","#143f54","#73e4e6"],"style":9,"reward":608,"goal":"Змейка · 150 очков"},{"index":20,"name":"Ботинки · Кадет","colors":["#6685bd","#334865","#c5dcff"],"style":0,"reward":609,"goal":"Бронепост · 200 очков"},{"index":21,"name":"Ботинки · Патруль","colors":["#887ea1","#484156","#e5daf5"],"style":10,"reward":610,"goal":"Бронепост · 500 очков"},{"index":22,"name":"Ботинки · Командир","colors":["#c1a04e","#6a5421","#fff0ad"],"style":9,"reward":611,"goal":"Бронепост · 800 очков"}],"hat":[{"index":7,"name":"Шапка · Кубики","colors":["#a788ed","#51407d","#e4d7ff"],"style":2,"reward":600,"goal":"Кварталы · 150 очков"},{"index":8,"name":"Наушники · Техно","colors":["#4ba9ce","#20536b","#b6ecff"],"style":4,"reward":601,"goal":"Кварталы · 400 очков"},{"index":9,"name":"Шапка · Архитектор","colors":["#f5ba4a","#815b23","#fff0ad"],"style":3,"reward":602,"goal":"Кварталы · 900 очков"},{"index":10,"name":"Шапка · Разведчик","colors":["#9cb575","#4e6432","#e1efb8"],"style":2,"reward":603,"goal":"Сапёр · 20 очков"},{"index":11,"name":"Наушники · Сигнал","colors":["#dc884c","#793e24","#ffddaa"],"style":4,"reward":604,"goal":"Сапёр · 50 очков"},{"index":12,"name":"Шапка · Эксперт","colors":["#c8d6df","#596a79","#faffff"],"style":3,"reward":605,"goal":"Сапёр · 88 очков"},{"index":13,"name":"Шапка · Ягоды","colors":["#e16783","#813049","#ffd0df"],"style":2,"reward":606,"goal":"Змейка · 30 очков"},{"index":14,"name":"Наушники · Тайга","colors":["#35ad85","#1b5b4b","#acf0d4"],"style":4,"reward":607,"goal":"Змейка · 80 очков"},{"index":15,"name":"Шапка · Питон","colors":["#257585","#143f54","#73e4e6"],"style":3,"reward":608,"goal":"Змейка · 150 очков"},{"index":16,"name":"Шапка · Кадет","colors":["#6685bd","#334865","#c5dcff"],"style":2,"reward":609,"goal":"Бронепост · 200 очков"},{"index":17,"name":"Наушники · Патруль","colors":["#887ea1","#484156","#e5daf5"],"style":4,"reward":610,"goal":"Бронепост · 500 очков"},{"index":18,"name":"Шапка · Командир","colors":["#c1a04e","#6a5421","#fff0ad"],"style":3,"reward":611,"goal":"Бронепост · 800 очков"}]};
  window.QuizWardrobeRewards=rewardItems;
  const options = {
    skin: ['Персик', 'Фарфор', 'Мёд', 'Бронза', 'Каштан', 'Какао'],
    hair: ['Чёлка', 'Каре', 'Кудри', 'На бок', 'Два пучка', 'Волны', 'Ирокез', 'Без волос','Две косы','Высокий хвост'],
    color: ['Графит', 'Шоколад', 'Блонд', 'Рыжий', 'Сирень', 'Бирюза'],
    top: ['Худи', 'Бомбер', 'Пуховик', 'Смайл', 'Пиджак', 'Сердце', 'Молния', 'Моряк','Лагуна','Золотая молния','Блуза с бантом','Кардиган с жемчугом',"Худи · Мята","Бомбер · Вишня","Пуховик · Арктика","Футболка · Солнце","Жакет · Лаванда","Свитшот · Облако","Худи · Космос","Бомбер · Лес","Мандарин","Ледник","Кораллы","Зефир","Какао","Ночной город","Лимонад","Тропики","Черника","Песчаный берег","Аквамарин","Гранат","Дуэт", "Ритм", "Эрудит", "Марафон", "Новый год", "Рождество", "Старый Новый год", "Крещение", "День студента", "День святого Валентина", "День защитника Отечества", "8 Марта", "Масленица", "Весеннее равноденствие", "День смеха", "День космонавтики", "Вербное воскресенье", "Пасха", "Праздник Весны и Труда", "День Победы", "День славянской письменности и культуры", "Последний звонок", "День защиты детей", "День России", "Троица", "Иван Купала", "День семьи, любви и верности", "День знаний", "День учителя", "Хеллоуин", "День народного единства"],
    pants: ['Синие', 'Джинсы', 'Карго', 'Джоггеры', 'Лиловые','Карго «Тайга»','Джоггеры «Неон»','Северное сияние','Плиссе · Слива','Юбка · Клетка'],
    shoes: ['Белые', 'Синие', 'Красные', 'Зелёные', 'Розовые','Лёд','Закат','Золото','Золотая монограмма','Туфли с бантом','Ботильоны'],
    hat: ['Без шапки', 'Помпон', 'Кепка', 'Панама', 'Наушники', 'Корона', 'Лягушка'],
    glasses: ['Без очков', 'Круглые', 'Квадратные', 'Солнечные']
  };
  if(!window.staffKit)for(const [part,items] of Object.entries(rewardItems)) options[part].push(...items.map(x=>x.name));
  if(window.staffKit){options.top=staffKit.names;options.pants.splice(5,3);options.shoes.splice(5,4)}
  const skins = [
    ['#ffcea4','#ed956f'],['#ffe3c9','#f0ae98'],['#efb67e','#cc794d'],
    ['#ce855a','#a6513d'],['#a65d43','#803b35'],['#754036','#542a2a']
  ];
  const hairColors = [
    ['#362e45','#615773','#231f35'],['#814539','#b96747','#502c33'],
    ['#ffda84','#fff2b0','#dc853d'],['#ed703a','#ffaf52','#b33f28'],
    ['#995ad6','#db94ff','#6334a4'],['#279f9d','#65e1c6','#17626f']
  ];
  const jackets = [
    ['#8960e8','#5336ae','#bba2ff'],['#189894','#0f6368','#80ebd1'],
    ['#ff8536','#cd452c','#ffc563'],['#ffd343','#f59026','#fff292'],
    ['#314679','#202c52','#6482b4'],['#fb729c','#c43769','#ffabc3'],
    ['#30354f','#171f34','#baee69'],['#fff6e5','#a9b2ce','#334d89'],['#11cdb0','#075f60','#afffed'],['#efac21','#965610','#fff5bb'],['#eaa7ad','#aa546a','#fff3e4'],['#723955','#462039','#edaac2'],["#66cdb0", "#287a66", "#d5fff0"],["#ae355b", "#622240", "#ffb8cc"],["#d5e7f5", "#6b8eac", "#ffffff"],["#ffd25a", "#bf7d20", "#fff4b0"],["#a68add", "#64508f", "#e2d4ff"],["#ece5f1", "#a49ab6", "#ffffff"],["#4f4b91", "#27234d", "#b4acff"],["#508c60", "#254e36", "#bfe9b3"],["#ee8e43", "#a64c22", "#ffe1aa"],["#83c6de", "#3d738f", "#e0faff"],["#e5797d", "#96414d", "#ffe2d2"],["#e9b9da", "#9f7197", "#fff2ff"],["#b28b72", "#675044", "#ead3ba"],["#414a5f", "#202836", "#a8c5e5"],["#ddd95c", "#8c9134", "#fffbb5"],["#3db49c", "#216f67", "#b2f5d7"],["#7365ac", "#403765", "#d0c2f4"],["#cdb686", "#8f744c", "#fff3cf"],["#53c6c8", "#26797f", "#c8ffff"],["#9e4960", "#5e2b40", "#f6adc1"],["#33dbbc", "#1c7262", "#b3f9ec"], ["#db8b33", "#72491c", "#f9d8b3"], ["#5a33db", "#301c72", "#c3b3f9"], ["#3cdb33", "#21721c", "#b7f9b3"], ["#db336d", "#721c3a", "#f9b3cb"], ["#339edb", "#1c5372", "#b3e0f9"], ["#cfdb33", "#6c721c", "#f4f9b3"], ["#b533db", "#5f1c72", "#e9b3f9"], ["#33db84", "#1c7246", "#b3f9d5"], ["#db5333", "#722d1c", "#f9c0b3"], ["#3344db", "#1c2572", "#b3baf9"], ["#75db33", "#3e721c", "#cef9b3"], ["#db33a6", "#721c57", "#f9b3e3"], ["#33d7db", "#1c7072", "#b3f7f9"], ["#dbae33", "#725b1c", "#f9e6b3"], ["#7d33db", "#421c72", "#d1b3f9"], ["#33db4c", "#1c7229", "#b3f9bd"], ["#db334b", "#721c28", "#f9b3bd"], ["#337cdb", "#1c4172", "#b3d1f9"], ["#addb33", "#5a721c", "#e6f9b3"], ["#d733db", "#701c72", "#f7b3f9"], ["#33dba6", "#1c7257", "#b3f9e3"], ["#db7533", "#723e1c", "#f9ceb3"], ["#4433db", "#251c72", "#bab3f9"], ["#52db33", "#2c721c", "#c0f9b3"], ["#db3383", "#721c45", "#f9b3d4"], ["#33b4db", "#1c5e72", "#b3e9f9"], ["#dbd033", "#726c1c", "#f9f4b3"], ["#9f33db", "#531c72", "#e0b3f9"], ["#33db6e", "#1c723a", "#b3f9cb"], ["#db3d33", "#72211c", "#f9b7b3"]
  ];
  const pants = [['#39456d','#222745'],['#558ee2','#345eaa'],['#8ca069','#526643'],
    ['#363449','#202038'],['#c799f0','#8755bb'],['#39786b','#164a46'],['#302848','#baff38'],['#343a83','#7af3e4'],['#faf0e2','#dcc3cc'],['#343046','#211c32']];
  const shoes = ['#fff9e9','#344b84','#ff5756','#4ec894','#fe92b0','#65d6fe','#ff7246','#f5b718','#ca8b23','#a63857','#31293d'];
  jackets.push(...rewardItems.top.map(x=>x.colors));pants.push(...rewardItems.pants.map(x=>x.colors.slice(0,2)));shoes.push(...rewardItems.shoes.map(x=>x.colors[0]));
  const ink = '#2b2039', white = '#fffaf1';
  // All path data and paint values come from our own fixed palettes.
  // No IDs, duplicate SVG definitions or user-supplied markup in a crowded lobby.
  function path(d, fill, edge = 'none', width = 2.6) {
    return `<path d="${d}" fill="${fill}" stroke="${edge}" stroke-width="${width}"/>`;
  }
  const shape = (d, fill) => path(d, fill, ink);
  const line = (d, stroke = ink, width = 2.3) => path(d, 'none', stroke, width);
  function oval(x, y, rx, ry, fill, edge = 'none', width = 2.6) {
    return `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${fill}" stroke="${edge}" stroke-width="${width}"/>`;
  }
  const flip = s => '<g transform="translate(128 0) scale(-1 1)">' + s + '</g>';
  const pair = s => s + flip(s);
  const group = (name, content) => '<g class="qc-' + name + '">' + content + '</g>';

  function legs(o) {if(window.staffKit)o={...o,pants:o.pants>=5?o.pants+3:o.pants,shoes:o.shoes>=5?o.shoes+4:o.shoes};
    const [base, dark] = pants[o.pants];
    const shoe = shoes[o.shoes];const clothing=rewardItems.pants.find(x=>x.index===o.pants),footwear=rewardItems.shoes.find(x=>x.index===o.shoes);o={...o,pants:clothing?.style??o.pants,shoes:footwear?.style??o.shoes};
    const trim = [
      line('M45 128h16', '#7080a3', 2.5),
      line('M44 129h16', '#a7d7ff', 4) + line('M47 118v7', '#a7d7ff', 1.5),
      path('M42 119h11v8H43Z', dark, ink, 1.6) + line('M44 122h7', '#cfda99', 1.6),
      line('M47 116v12', o.pants===6?dark:'#f3eada', 2.6),
      line('M45 123h15m-14 5h14', o.pants===7?dark:'#ffdaff', 2.6)
    ][({5:2,6:3,7:4})[o.pants]??o.pants]||"";
    const leg = shape('M43 110H64L61 134H43Q40 129 43 110Z',base)
      + path('M56 115H63L60 132H54Z',dark) + trim
      + (o.shoes===10?shape('M42 126H61V140H33Q33 133 42 132Z',shoe)+line('M44 129H59','#ffca60',2):o.shoes===9?shape('M33 140Q35 131 43 133L60 135V141H33Z',shoe)+path('M38 130L44 133L50 130V136L44 134L38 136Z','#ffd28e'):shape('M43 131Q46 129 51 131L59 132Q62 132 62 136V141Q62 145 58 145H36Q32 145 32 141Q32 134 43 131Z',shoe)
      + path('M33 139Q45 141 61 138V141Q61 144 58 144H36Q33 144 33 141Z',o.shoes===8?'#644034':white)
      + (o.shoes===8 ? path('M35 138L41 134L42 137L59 133L56 136Z','#ffdf79') + line('M53 135l2 2m-2 0l2-2M39 137h1','#623611',1.1) : '')
      + line('M35 140H60',ink,1.7) + line('M43 132L46 135M49 132L52 135',o.shoes>=5?['#25427f','#651d57','#45260c','#fffbeb'][o.shoes-5]:o.shoes ? white : '#757699',1.8));
    return group('leg qc-left',leg) + flip(group('leg qc-right',leg))+(o.pants>=8?shape('M43 112H85L92 128Q64 133 36 128Z',o.pants===8?'#753866':'#304568')+line('M49 117L46 128M59 117L58 129M69 117L70 129M79 117L82 128',o.pants===8?'#dc91bc':'#9ecad9',2)+(o.pants===9?line('M40 123H88M39 126H89','#f0d9ab',1):''):'');
  }

  function torso(o) {
    if(window.staffKit)return staffKit.jacket(o.top);
    const [base,dark,light] = window.staffKit?staffKit.colors[o.top]:jackets[o.top];
    const body = shape('M55 81Q44 80 42 91L41 110Q40 118 47 118H81Q88 118 87 110L86 91Q84 81 73 81Z',base)
      + path('M42 112Q63 116 80 110L81 89L85 94L86 112Q86 117 80 117H46Q42 117 42 112Z',dark);
    const parts = [
      () => shape('M61 91Q40 90 43 80Q45 76 56 81H72Q83 76 85 80Q88 90 67 91Z',dark)
        + line('M57 91v9m14-9v6',white,2.8)
        + path('M54 105H74L78 111H50Z',dark) + line('M55 104H73',light,2),
      () => line('M64 87V116',white,2.8)
        + line('M44 113H84',white,2)
        + oval(54,99,6,6,'#ffda5e',white,1.8)
        + line('M52 102L55 96M56 102L59 96',ink,1.6)
        + line('M75 103L80 108',dark,2.8),
      () => line('M43 95H85M43 106H85',dark,2.6)
        + line('M47 92H58M47 103H58',light,2.1)
        + line('M64 87V117',ink,3.6) + line('M64 89V96',white,2),
      () => oval(64,101,10,10,'#ffb12f',ink,2)
        + line('M60 98V100M68 98V100M60 104Q64 108 68 104',ink,2.3),
      () => path('M51 84H77L64 111Z',white)
        + path('M60 86H68L66 91L68 102L64 107L60 102L62 91Z','#e4544a')
        + pair(path('M49 87L54 86L64 110L48 96L53 94Z',light,ink,1.7))
        + oval(64,113,2,2,'#ffde82'),
      () => path('M64 110Q45 97 56 93Q61 91 64 96Q67 91 72 93Q83 97 64 110Z',white)
        + line('M48 113H80',light,2),
      () => path('M63 90H73L66 99H72L57 113L61 103H55Z',light)
        + pair(line('M48 91V100',light,2.3)),
      () => line('M43 95H85M43 103H85M44 111H84',light,3.8)
        + path('M49 85H79L66 95L69 102L64 100L59 102L62 95Z','#eb5559')
    ];
    if(o.top===10)return body+path('M49 84H79L64 99Z',light)+shape('M53 87L64 91L75 87V97L64 94L53 97Z',dark)+oval(64,92,3,3,'#ffc75b');
    if(o.top===11)return body+path('M51 84H77L64 102Z',light)+line('M64 102V116',dark,3)+[103,109,115].map(y=>oval(64,y,2,2,white)).join('');
    const reward=rewardItems.top.find(x=>x.index===o.top);const game=reward?Math.floor((reward.reward-600)/3):-1;const badge=game<0?'':shape('M70 91H83V110H70Z',dark)+[path('M73 105H80V101H76V94H73Z',light),path('M76 95L81 100L76 105L71 100Z',light),line('M73 105H80V101H74V97H80',light,2.4),line('M73 96L77 99L81 96M73 102L77 105L81 102',light,2.1)][game];
    return body + badge + parts[({...{12:0,13:1,14:2,15:3,16:4,17:5,18:0,19:1,20:4,21:5,22:6,23:7,24:0,25:1,26:2,27:3,28:4,29:5,30:6,31:7,32:0,33:1,34:2,35:3,36:4,37:5,38:6,39:7,40:0,41:1,42:2,43:3,44:4,45:5,46:6,47:7,48:0,49:1,50:2,51:3,52:4,53:5,54:6,55:7,56:0,57:1,58:2,59:3,60:4,61:5,62:6,63:1,64:0,65:4,66:1,67:0,68:4,69:1,70:0,71:4,72:1,73:0,74:4},8:0,9:6})[o.top]??o.top]();
  }

  function arms(o) {
    const [skin,shade] = skins[o.skin];
    const [base,dark,light] = window.staffKit?staffKit.colors[o.top]:jackets[o.top];
    const sleeve = window.staffKit?base:[base,white,base,'#ffecc2',base,base,base,base,base,base,base,base][o.top<12?o.top:{12:0,13:1,14:2,15:3,16:4,17:5,18:0,19:1,20:4,21:5,22:6,23:7,24:0,25:1,26:2,27:3,28:4,29:5,30:6,31:7,32:0,33:1,34:2,35:3,36:4,37:5,38:6,39:7,40:0,41:1,42:2,43:3,44:4,45:5,46:6,47:7,48:0,49:1,50:2,51:3,52:4,53:5,54:6,55:7,56:0,57:1,58:2,59:3,60:4,61:5,62:6,63:1,64:0,65:4,66:1,67:0,68:4,69:1,70:0,71:4,72:1,73:0,74:4}[o.top]];
    const cuff = [dark,base,dark,base,light,dark,light,light,dark,light,light,light][o.top<12?o.top:{12:0,13:1,14:2,15:3,16:4,17:5,18:0,19:1,20:4,21:5,22:6,23:7,24:0,25:1,26:2,27:3,28:4,29:5,30:6,31:7,32:0,33:1,34:2,35:3,36:4,37:5,38:6,39:7,40:0,41:1,42:2,43:3,44:4,45:5,46:6,47:7,48:0,49:1,50:2,51:3,52:4,53:5,54:6,55:7,56:0,57:1,58:2,59:3,60:4,61:5,62:6,63:1,64:0,65:4,66:1,67:0,68:4,69:1,70:0,71:4,72:1,73:0,74:4}[o.top]];
    const arm = shape('M27 108Q22 115 27 120Q32 124 38 119Q42 114 37 110Z',skin)
      + line('M28 118Q32 120 35 117',shade,2)
      + shape('M46 85Q38 82 34 89L25 105Q22 110 28 112L35 115Q39 116 41 110L48 96Q51 89 46 85Z',sleeve)
      + line('M27 106L39 111',cuff,4)
      + (o.top === 2 || o.top === 7 ? line('M31 98L42 103M35 91L46 96',cuff,2.6) : '')
      + (o.top === 3 ? path('M31 95L35 88Q38 83 45 86L47 96L43 101Z',base) + line('M31 95L43 101',dark,3) : '');
    return group('arm qc-left',arm) + flip(group('arm qc-right',arm));
  }
  function hair(o) {
    if (o.hair === 7) return ['', ''];
    const [base, shine, dark] = hairColors[o.color];
    const cap = shape('M26 58Q16 13 64 13Q112 13 102 58Z',dark);
    const long = shape('M64 15Q25 14 23 47L19 80Q19 91 40 93H88Q109 91 109 80L105 47Q103 14 64 15Z',base);
    const swept = shape('M28 58Q18 42 30 26Q42 9 69 15Q91 13 102 34L100 59L90 45Q73 44 64 33Q55 48 34 47Z',base);
    const glint = line('M35 31Q41 23 50 22M57 21H59',shine,3.5);
    switch(o.hair) {
      case 8:return [cap,swept+glint+pair([0,1,2,3].map(i=>oval(28-i%2*3,63+i*9,7-i*.6,7,base,dark,2)).join('')+oval(25,94,5,3,'#ff7594'))];
      case 9:return [cap+shape('M58 26Q77 -9 103 19Q118 38 109 87Q91 74 92 44Q91 27 69 36Z',base)+line('M87 17Q106 20 105 51',shine,3),swept+glint];
      case 0: return [cap,
        shape('M28 58L21 38L28 40Q25 27 38 21Q53 15 51 13Q60 10 63 15Q80 10 95 20L91 22Q108 30 104 47L100 58L92 44L86 49L76 40Q73 46 60 49L63 42Q53 50 42 47L45 42L34 48Z',base) + glint];
      case 1: return [long,
        shape('M23 72L23 42Q26 12 64 12Q102 12 105 42V72L95 77L91 42L81 43L78 37L77 44H46L44 37L41 44L36 43L33 77Z',base)
        + line('M35 30Q44 22 56 21M63 21H67',shine,3.8)];
      case 2: return [cap,
        shape('M24 58Q10 50 19 39Q12 29 29 26Q32 17 44 18Q52 10 66 15Q81 11 88 21Q103 18 102 30Q118 36 107 48Q108 57 99 58L93 46Q84 49 78 42Q68 53 56 42Q43 51 37 43L31 57Z',base)
        + line('M29 33Q31 27 37 29M42 24Q46 19 51 22M58 19Q61 16 67 19',shine,3.6)];
      case 3: return [cap,
        shape('M28 57Q19 49 25 36L17 39Q26 7 75 13Q90 13 92 21Q109 23 102 56L96 50L83 33Q67 48 45 49L50 43Q43 48 32 48Z',base)
        + line('M34 31Q44 22 62 21M69 21H73',shine,3.8)];
      case 4: return [pair(oval(26,31,17,17,base,ink) + line('M16 29Q17 23 24 22',shine,3.4)
        + line('M36 20L42 31','#f36f82',5)) + cap,swept + glint];
      case 5: return [shape('M64 14Q20 12 22 52Q12 59 19 69Q7 89 24 94Q34 109 51 91H77Q94 109 104 94Q121 89 109 69Q116 59 106 52Q108 12 64 14Z',base)
        + pair(line('M28 71Q23 83 33 87',shine,3.5)),
        shape('M28 72Q15 49 24 33Q27 11 63 13Q94 9 103 33Q113 56 100 72Q102 53 90 39Q77 40 68 29Q61 45 36 48Q28 55 28 72Z',base)
        + glint];
      default: return [cap,shape('M27 57Q16 38 35 26L32 19L46 23L45 15L57 20L67 11L71 18L86 16L84 22Q106 27 100 56L91 38Q76 33 64 48L56 39L55 45L43 38L34 40Z',base)
        + line('M43 29L58 25M65 23L71 22',shine,3.5)];
    }
  }

  function face(o, motion) {
    const [skin, shade] = skins[o.skin];
    const smile = ['happy','jump','cheer','dance'].includes(motion), sad = motion === 'sad';
    const face = pair(oval(29,61,9,10,skin,ink) + oval(29,62,5,5,shade))
      + shape('M28 54Q28 18 64 18Q100 18 100 54V60Q100 87 64 87Q28 87 28 60Z',skin)
      + path('M30 59Q33 80 64 82Q95 80 98 59Q100 86 64 86Q28 86 30 59Z',shade);
    const cheek = oval(39,69,6.3,3,o.skin < 3 ? '#ff947e' : '#e47566');
    const brow = line(sad ? 'M40 51Q48 50 51 46' : 'M41 50Q46 47 51 49',ink,2.5);
    const eye = smile ? line('M41 62Q46 52 52 62',ink,3.7)
      : sad ? line('M41 60Q47 65 52 59',ink,3.4)
      : group('blink',oval(47,60,4.8,6.3,ink) + oval(48,57.5,1.7,1.8,white));
    const mouth = smile ? path('M55 69Q64 72 73 69Q72 80 64 80Q56 80 55 69Z',ink,ink,1.8)
        + path('M59 76Q64 72 69 76Q64 82 59 76Z','#ff7584')
      : line(sad ? 'M58 76Q64 69 70 76' : 'M58 70Q64 76 70 70',ink,2.8);
    return face + pair(cheek+brow+eye) + mouth+(o.gender===1?'<path fill="none" stroke="#2b2039" stroke-width="2.1" d="M44 57L39 53M43 60L38 58M84 57L89 53M85 60L90 58"/><g fill="#ffcf56" stroke="#74442b" stroke-width="1.2"><circle cx="28" cy="70" r="3.4"/><circle cx="100" cy="70" r="3.4"/></g>':'');
  }

  function eyewear(o) {
    if (!o.glasses) return '';
    const round = o.glasses === 1, shades = o.glasses === 3;
    const glass = shades ? '#26223be8' : '#b9f5ff20';
    const lens = round ? oval(46,60,13,12,glass,ink,2.7)
      : path('M33 51H56Q60 51 59 56L58 65Q57 70 50 70H41Q34 70 33 65L31 56Q30 51 33 51Z',glass,ink,2.7);
    return line('M58 58Q64 55 70 58',ink,3)
      + pair(line('M28 54L33 56',ink,3) + lens
        + line('M37 59L41 55',shades ? '#989ab5' : white,2.2));
  }

  function hat(o) {
    const item=rewardItems.hat.find(x=>x.index===o.hat);
    if(item){const paint=hat({...o,hat:item.style}),old=item.style===2?['#3276e9','#79bbff']:item.style===4?['#7461c2','#433478']:['#ffd343','#e68e21'];return paint.replace(/#[\da-fA-F]{6}/g,c=>{if(['#2b2039','#fffaf1'].includes(c))return c;return item.colors[c===old[1]?2:0]})}

    switch(o.hat) {
      case 1: return oval(64,11,10,9,white,ink)
        + shape('M22 39Q24 9 64 9Q104 9 106 39Z','#ea4257')
        + line('M39 33Q41 24 50 20M53 33L55 22','#ff8b83',3.5)
        + shape('M21 41V36Q21 32 27 31Q64 25 101 31Q107 32 107 36V41Q107 46 102 45Q64 39 26 45Q21 46 21 41Z','#ff5f64')
        + path('M72 33L85 34L84 42L71 41Z',white,ink,1.5);
      case 2: return oval(60,12,6,4,'#68c9ff',ink)
        + shape('M21 43Q21 10 60 10Q99 8 105 38Q57 34 23 43Z','#417bf4')
        + line('M34 35Q37 19 56 15','#73c1ff',3)
        + path('M74 17L77 22L83 23L78 27L79 32L74 29L69 32L70 27L65 23L71 22Z','#fff3ac')
        + shape('M49 39Q97 28 113 41Q117 47 104 47Q92 42 49 39Z','#619bff');
      case 3: return shape('M22 36L31 12Q32 8 42 8H86Q96 8 97 12L106 36Z','#ffbf36')
        + path('M30 26H98L101 33H27Z','#e8793b')
        + shape('M16 44L25 33Q64 26 103 33L112 44Q115 51 104 49Q64 38 24 49Q13 51 16 44Z','#ffdb68')
        + line('M39 16H53','#fff3a5',3);
      case 4: return line('M19 54Q17 10 64 10Q111 10 109 54',ink,10)
        + line('M19 54Q17 10 64 10Q111 10 109 54','#ad93ff',5)
        + pair(shape('M23 44Q15 44 15 55V63Q15 74 25 74H29Q33 74 33 69V49Q33 44 29 44Z','#7156cb')
          + line('M25 49V68','#c2b8ff',4));
      case 5: return shape('M34 34L29 9L49 21L64 3L79 21L99 9L94 34Q64 28 34 34Z','#ffc137')
        + line('M37 28Q64 22 91 28','#fff299',4)
        + path('M64 12L71 20L64 27L57 20Z','#ff6673',ink,1.8);
      case 6: return shape('M22 44Q16 9 64 9Q112 9 106 44Q63 38 23 44Z','#8cda6b')
        + pair(oval(39,18,12,12,'#8cda6b',ink) + oval(39,18,8,8,white) + oval(40,18,4,5,ink)
          + oval(39,16,1.4,1.4,white) + oval(44,34,5,2.8,'#fe937b'))
        + line('M55 30Q64 37 73 30',ink,2.5);
      default: return '';
    }
  }
  function normalize(input) {
    const look = {};
    for (const key of Object.keys(options)) {
      const value = input?.[key];
      look[key] = Number.isInteger(value) && value >= 0 && value < options[key].length ? value : 0;
    }
    look.gender=input?.gender===1?1:0;return look;
  }
  function effects(motion) {
    if(motion === 'sad') return group('tear',path('M43 64Q35 74 43 75Q51 74 43 64Z','#65ceff','#30679d',1.6));
    if(!['happy','cheer','jump'].includes(motion)) return '';
    return group('spark',pair(path('M11 36L14 44L20 46L14 49L11 57L8 49L2 46L8 44Z','#ffd351','#955022',1.4)));
  }
  function draw(input, mode = 'idle') {
    const motion = ['excellent','dismiss','idle','happy','sad','dance','wave','jump','cheer','sway','float','flip','spin','star'].includes(mode) ? mode : 'idle';
    const o = normalize(input);
    const [back,front] = hair(o);
    const head = group('head',face(o,motion==='excellent'?'happy':motion==='dismiss'?'sad':motion)+front+eyewear(o)+hat(o)+effects(motion));
    const body = legs(o)+torso(o);
    const person = back + body + (['idle','sad'].includes(motion) ? arms(o)+head : head+arms(o));
    return `<span class="qc-view ${mode==="sway"?"c-sway":mode==="float"?"c-float":""}"><svg data-qc-mode="${motion}" data-qc-look='${JSON.stringify(o)}' xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 152" width="100%" height="100%" class="qc-art qc-${motion}" aria-hidden="true" focusable="false" stroke-linecap="round" stroke-linejoin="round">`
      + group('shadow',oval(64,143,36,5,'#2c213738')) + group('body',person) + '</svg>'+ (window.staffKit?staffKit.print(motion):'')+'</span>';
  }
  function sample(input, part) {
    const o = normalize(input);
    if (part === 'top') return torso(o) + arms(o) + oval(64,82,9,4,'#392c4e',ink,2);
    if (part === 'pants' || part === 'shoes') return legs(o);
    const [back,front] = hair(o);
    return back + face(o,'idle') + front + eyewear(o) + hat(o);
  }
  window.QuizArt = { options, draw, sample };
  // The build script reuses these same layers for the portal's static portraits.
  if (window.QuizArtExport === true) window.QuizArt.layers = input => {
    const o = normalize(input);
    const [back,front] = hair(o);
    return [torso(o) + arms({...o,skin:0}),back,face(o,'idle'),front,eyewear(o),hat(o)];
  };
})();
