from pathlib import Path
import xlsxwriter, csv, json, zipfile, collections as C
from openpyxl import load_workbook
data=Path('deliver/CSV')
dest=Path("deliver/ZikrTime-58-All-Cities.xlsx")
def readpath(f):
    with open(f,encoding='utf-8-sig',newline='') as h:yield from csv.DictReader(h)
def read(file):return readpath(data/(file+'.csv'))
cities=list(read('city-summary'))
stats=json.loads((data/'id-coverage.json').read_text())
pt=['fajr','sunrise','dhuhr','asr','maghrib','isha']
names=['Фаджр','Восход','Зухр','Аср','Магриб','Иша']
book=xlsxwriter.Workbook(str(dest),{'constant_memory':True,'strings_to_formulas':False,'strings_to_urls':False})
book.set_properties({'title':'Зикр-тайм • Все города','author':'ZikrTime','comments':'Версии Android 57 и 58. 19–20 декабря 2026 г.'})
def fmt(**kw):
    d=dict(font_name='Calibri',font_size=11,font_color='#163942',valign='vcenter')
    d.update(kw)
    return book.add_format(d)
title=fmt(bg_color='#0D3034',font_color='#FFFFFF',font_size=18,bold=True,indent=1)
caption=fmt(bg_color='#DDF3E9',font_color='#17544C',font_size=11,indent=1)
h=[fmt(bg_color=col,font_color='#FFFFFF',bold=True,text_wrap=True,align='center')for col in ('#145754','#284A59','#0B6556','#565371','#7D4F1D')]
styles={}
def body(i,k=0):
    a=i%2
    if (a,k)not in styles:
        bg=['#FFFFFF','#F1F6F5'][a]
        dic={0:{'indent':1},1:{'num_format':'#,##0;[Red]-#,##0;0','align':'center'},2:{'align':'center','num_format':'hh:mm'},3:{'align':'center','num_format':'+0;-0;0'},4:{'text_wrap':True,'indent':1},5:{'font_color':'#76500B','bg_color':'#FFF3D6','text_wrap':True,'indent':1},6:{'font_color':'#065244','bg_color':'#E3F7EF','indent':1},7:{'font_color':'#235596','underline':True,'indent':1}}
        styles[a,k]=fmt(**dict({'bg_color':bg},**dic[k]))
    return styles[a,k]
tabs=[]
def page(name,heading,detail,headers,widths,items,kinds=None,height=27,pin=2,groups=None,wrap=52):
    ws=book.add_worksheet(name)
    ws.hide_gridlines(2)
    ws.set_zoom(85)
    ws.set_tab_color(['#146658','#116252','#247362','#6D496A','#B47A3A','#53677A','#7E5321','#404191'][len(tabs)%8])
    ws.freeze_panes(3,pin)
    ws.set_landscape()
    ws.set_paper(8)
    ws.repeat_rows(0,2)
    ws.fit_to_pages(1,0)
    ws.set_footer('&LZikrTime  ·  57 → 58&R&P / &N')
    for col,w in enumerate(widths):ws.set_column(col,col,w)
    assert len(widths)==len(headers),(name,len(widths),len(headers))
    end=min(len(headers)-1,12)
    ws.set_row(0,42)
    ws.merge_range(0,0,0,end,heading,title)
    ws.set_row(1,28)
    ws.merge_range(1,0,1,end,detail,caption)
    ws.set_row(2,wrap)
    for col,v in enumerate(headers):ws.write(2,col,v,h[groups[col] if groups else 0])
    count=0
    for i,arr in enumerate(items,3):
        assert len(arr)==len(widths),(name,len(arr),len(widths))
        ws.set_row(i,height)
        for j,v in enumerate(arr):
            k=(kinds or {}).get(j,0)
            if isinstance(v,tuple):v,k=v
            if k==1 and v!='':v=int(v)
            if k==2 and v!='':v=(int(v[:2])*60+int(v[3:5]))/1440
            if k==3 and v!='':v=int(v)
            if k==7 and (v or '').startswith(('http://','https://')) and len(v)<2000:
                ws.write_url(i,j,v,body(i,7),'Перейти к источнику')
            else:ws.write(i,j,v,body(i,k))
        count+=1
    ws.autofilter(2,0,count+2,len(headers)-1)
    tabs.append((name,count))
    return ws
def seq(r,key,sp='   '):return sp.join(r[key+'_'+k] for k in pt)
def count(k):return len(stats[k]) if isinstance(stats[k],list)else stats[k]
total=sum(int(r['calculated'])for r in cities)
rows=[
    ['Охват','Городов',len(cities),'Каталог Android, реестр времени и оба прогона интерфейса сверены по ID.'],
    ['Охват','Дат на город',733,'2026 и 2027 целиком. Дополнительно 28 февраля, 29 февраля и 1 марта 2028 года.'],
    ['Охват','Пар город / дата',107018,'Порядок чисел на всех листах — Фаджр, восход, Зухр, Аср, Магриб, Иша. Восход выведен отдельно от пяти молитв.'],
    ['Происхождение','По городской таблице',107018-total,'Запись прочитана в приложении и равна комплекту поставки. Качество подтверждения по датам показано ниже.'],
    ['Происхождение','Подтверждённая дата',39771,'Шесть значений повторно извлечены из датированных снимков. Альтернативные таблицы учтены отдельно.'],
    ['Происхождение','Альтернативы',1460,'Второй источник. Сравнение той же даты и источника в CSV/alternatives.csv.'],
    ['Происхождение','Год не указан',1095,'Три города Дагестана. Позиции календаря сверены, принадлежность к 2026 году издатель явно не указал.'],
    ['Происхождение','Архив Саратова',30,'Ноябрь 2026. Сохранена копия первой сверки. Повторно получить датированный ответ не удалось.'],
    ['Расчёт','Расчётные дни',total,'Сравнение с независимой моделью на тех же координатах и параметрах. Это проверка вычислений. Местное решение о времени молитв может отличаться.'],
    ['Расчёт','Все 6 совпали',59814,'У оставшихся 6 308 пар максимальная разница с моделью составляет одну минуту.'],
    ['Расчёт','Полярные даты',379,'Применяется приближение для высоких широт. Для каждой даты проверьте способ расчёта.'],
    ['Нужно уточнить','Нет первоисточника',count('unresolved_primary'),'Есть дополнительная проверка внешними сервисами. Живой сайт Москвы учтён отдельно.'],
    ['Нужно уточнить','Частичный период',count('partial'),'Есть таблица на часть исследуемых дат. Срок покрытия и количество дней указаны на листе «Все города».'],
    ['Нужно уточнить','Есть спорные даты',count('review'),'Сигналы по длительности и соседним датам. Они не означают, что издатель ошибся.'],
    ['Отображение','Прогонов в сводке HTML',2,'Два диагностических прогона на Android 15. Ещё один прогон подписанного APK включён в эту книгу и папку Signed.'],
    ['Отображение','Подписанный APK',438,'Отдельно на листе «Эмулятор» выберите версию 58 APK. 146 городов по 3 состояния. В папке Signed записаны хеши приложений на устройствах.'],
    ['Результат','Изменённые дни',sum(int(r['changed_days'])for r in cities),'Изменилось хотя бы одно из шести времён. Подробные основания и данные издателя сохранены в приложенных файлах.']
]
page('Сводка','Зикр-тайм    /    Расписание намазов','Android 57 → 58     •     19–20 декабря 2026     •     Время в часовом поясе города',['Область','Показатель','Количество','Как читать результат'],[24,31,16,91],rows,{0:4,1:4,2:1,3:4},47,1,wrap=29)
def overview():
    for r in sorted(cities,key=lambda x:x['city']):
        yield [r['city'],r['id'],(r['primary_status'],6 if r['primary_status']=='полный интервал' else 5),r['scheduled_provider'] or 'Расчёт',r['published'],r['calculated'],r['first_date'],r['last_date'],r['uncertain'],r['changed_days'],r['days_to_review'],r['ui57_status'],r['ui58_status'],r['service_count_18_12'],r['service_count_19_12'],r['service_count_20_12'],r['notes'],r['link']]
page('Все города','01    /    Все города','В первом столбце можно отфильтровать город. Начало и конец относятся к опубликованным строкам. Для покрытия без пробелов проверяйте число дат.',
['Город','ID','Первоисточник','Расписание','По таблице','Расчёт','Первая дата','Последняя дата','Без года или архив','Версия 58 изменила','Уточнить дней','Эмулятор 57','Эмулятор 58','Сервисов 18.12','Сервисов 19.12','Сервисов 20.12','Примечание','Адрес'],[24,26,27,42,13,12,16,16,14,14,14,22,22,13,13,13,55,26],overview(),{3:4,4:1,5:1,8:1,9:1,10:1,11:4,12:4,13:1,14:1,15:1,16:4,17:7},54)
def dates():
    for r in read('date-control'):
        yield [r['city'],r['date'],r['id'],r['reference_type']]+[r[s+'_'+e]for s in ('before','after','ref','delta57','delta58')for e in pt]+[r['reference_source'],r['url']]
ws=page('Сверка по датам','02    /    Все шесть событий','Шесть контрольных дат на город. Разница в минутах равна времени приложения минус эталон. Полная выборка есть на листе «Все даты».',
['Город','Дата','ID','Вид эталона']+[p+' · '+v for p in ['57','58','Эталон','Δ57','Δ58']for v in names]+['Источник','Адрес'],[25,16,24,36]+[13]*30+[36,26],dates(),{**{i:2 for i in range(4,22)},**{i:3 for i in range(22,34)},3:4,34:4,35:7},42,2,[0]*4+[1]*6+[2]*6+[3]*6+[4]*12+[0]*2)
ws.conditional_format(3,28,878,33,{'type':'cell','criteria':'not between','minimum':-1,'maximum':1,'format':fmt(bg_color='#FFDEB0',font_color='#843712')})
def timeline(name):
    for r in read(name):
        arr=[r['city'],r['date'],r['id'],seq(r,'before'),seq(r,'after'),seq(r,'ref'),seq(r,'delta57'),seq(r,'delta58'),r['reference_type'],r['after_source'],r['zone'],r['utc'],r['polar']]
        if name=='deviations':arr+=[r['reason'],r['notes']]
        yield arr
labels=['Город','Дата','ID','57 · шесть времён','58 · шесть времён','Эталон · шесть времён','Δ57, мин','Δ58, мин','Эталон','Источник 58','Часовой пояс','UTC','Полярная оценка']
widths=[25,16,25,48,48,48,37,35,46,46,26,12,13]
page('Отклонения','03    /    Даты для сравнения','Фаджр   •   Восход   •   Зухр   •   Аср   •   Магриб   •   Иша.   Строка здесь может означать округление или особый метод.',labels+['Почему включена','Что проверить'],widths+[47,52],timeline('deviations'),{8:4,9:4,13:4,14:4},44)
page('Источники','04    /    Параметры и происхождение','Пользовательские поправки при сверке равны нулю. Данные разных школ и методов не усреднялись.',
['Город','ID','Регион','Другие названия','Широта','Долгота','Часовой пояс','Метод','Аср','Угол Фаджра','Угол Иша','Иша в минутах','Встроенные поправки','Как получено','Сервисы 19.12.26','Ссылка'],[23,24,22,65,17,17,24,31,24,14,14,15,28,42,58,27],([r[k]for k in 'city id region aliases lat lon zone method madhab fajr_angle isha_angle isha_minutes offsets retrieval services_on_control_date link'.split()]for r in cities),{2:4,3:4,7:4,8:4,13:4,14:4,15:7},64)
def ui():
    checks=[('57','deliver/Android-iOS/57/comparison.csv'),('58','deliver/Android-iOS/58/comparison.csv')]
    if Path('deliver/Signed/comparison.csv').exists():checks.append(('58 APK','deliver/Signed/comparison.csv'))
    for code,path in checks:
        for t in readpath(path):
            yield [t['ru'],t['id'],t['date'],code,{'day':'выбор','reopen':'перезапуск','tomorrow':'новая дата'}[t['phase']], '   '.join(t[k] for k in pt),t['next_prayer'],t['source'],t['status'],t['issues'],str(t.get('screenshot',''))]
page('Эмулятор','05    /    Контроль интерфейса','Видимые часы и следующий намаз. Данные о системном сигнале и виджете смотрите в comparison.csv каждой версии.',
['Город','ID','Дата','Версия','Действие','Экран · шесть времён','Следующий','Источник','Итог','Отклонения','Кадр в исходном архиве'],[24,23,16,12,19,45,24,46,18,40,44],ui(),{7:4,9:4},38)
page('Все даты','06    /    Все 107 018 строк','Фаджр   •   Восход   •   Зухр   •   Аср   •   Магриб   •   Иша.    Индивидуальные значения в машиночитаемом виде лежат в CSV/all-days.csv.',labels,widths,timeline('all-days'),{},22)
book.close()
print('SHEETS',tabs,flush=True)
wb=load_workbook(dest,read_only=True)
assert len(wb.worksheets)==len(tabs)
for name,n in tabs:
    assert wb[name].max_row==n+3,(name,n,wb[name].max_row)
assert wb['Эмулятор'].max_row==1317
assert wb['Все города'].max_row==149 and wb['Сверка по датам'].max_row==879 and wb['Все даты'].max_row==107021
assert wb['Все даты']['D4'].value and len(wb['Все даты']['D4'].value.split())==6
assert zipfile.ZipFile(dest).testzip()==None
print('VERIFIED',dest.stat().st_size)
