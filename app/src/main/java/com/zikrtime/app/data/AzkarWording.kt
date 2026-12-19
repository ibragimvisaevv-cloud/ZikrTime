package com.zikrtime.app.data

/** Explanatory translations only. The Arabic, source and counts belong to the base entry. */
internal data class AzkarWording(val title: String, val meaning: String)

internal fun AzkarEntry.wording(language: String): AzkarWording = when (language) {
    "ru" -> AzkarWording(titleRu, meaningRu)
    else -> localizedAzkar[language]?.get(id) ?: AzkarWording(titleEn, meaningEn)
}

private val localizedAzkar = mapOf(
    "tr" to mapOf(
        "morning_kingdom" to AzkarWording(
            "Bugünün hayrını dilemek",
            "Sabaha eriştik. Mülk Allah’ındır. Hamd Allah’a mahsustur. Tek olan Allah’tan başka ibadete layık ilah yoktur. O’nun ortağı yoktur. Mülk de hamd de O’nundur. O’nun her şeye gücü yeter. Rabbim, bu günün ve sonrasının hayrını Senden dilerim. Bu günün ve sonrasının şerrinden Sana sığınırım. Rabbim, tembellikten ve yaşlılığın sıkıntılarından Sana sığınırım. Rabbim, cehennem ve kabir azabından Sana sığınırım.",
        ),
        "morning_bika" to AzkarWording(
            "Senin sayende sabaha eriştik",
            "Allah’ım, Senin sayende sabaha ve akşama erişir, Senin sayende yaşar ve ölürüz. Dirilişten sonra dönüşümüz Sanadır.",
        ),
        "ikhlas" to AzkarWording(
            "İhlâs suresi",
            "Rahmân ve Rahîm olan Allah’ın adıyla.\nDe ki, O Allah birdir. Allah Samed’dir. Herkes O’na muhtaçtır, O kimseye muhtaç değildir. O doğurmamış ve doğmamıştır. Hiçbir şey O’na denk değildir.",
        ),
        "falaq" to AzkarWording(
            "Felak suresi",
            "Rahmân ve Rahîm olan Allah’ın adıyla.\nDe ki, yarattığı şeylerin şerrinden, çöktüğünde gecenin karanlığının şerrinden, düğümlere üfleyenlerin şerrinden ve kıskandığında kıskanç kişinin şerrinden sabahın Rabbine sığınırım.",
        ),
        "nas" to AzkarWording(
            "Nâs suresi",
            "Rahmân ve Rahîm olan Allah’ın adıyla.\nDe ki, insanların kalplerine vesvese veren, sonra geri çekilen, cinlerden ve insanlardan olan vesvesecinin şerrinden insanların Rabbine, insanların hükümdarına, insanların ilahına sığınırım.",
        ),
        "sayyid_istighfar" to AzkarWording(
            "Seyyidü’l-istiğfar",
            "Allah’ım, Sen benim Rabbimsin. Senden başka ibadete layık ilah yoktur. Beni Sen yarattın ve ben Senin kulunum. Gücüm yettiğince Sana verdiğim söz ve ahde bağlıyım. Yaptıklarımın şerrinden Sana sığınırım. Bana verdiğin nimetleri ve kendi günahımı itiraf ediyorum. Beni bağışla, çünkü günahları Senden başka bağışlayan yoktur.",
        ),
        "bismillah_protection" to AzkarWording(
            "Allah’ın adıyla",
            "Adı anıldığında yerde ve gökte hiçbir şeyin zarar veremeyeceği Allah’ın adıyla. O her şeyi işitir ve bilir.",
        ),
        "subhanallah_100" to AzkarWording(
            "Tesbih ve hamd",
            "Allah’ı her türlü eksiklikten uzak tutar, O’na hamdederim.",
        ),
        "morning_creation_praise" to AzkarWording(
            "Sabah tesbihi",
            "Yarattıklarının sayısınca, rızası ölçüsünce, Arşının ağırlığınca ve sözlerinin mürekkebi kadar Allah’ı her türlü eksiklikten uzak tutar, O’na hamdederim.",
        ),
        "evening_kingdom" to AzkarWording(
            "Bu gecenin hayrını dilemek",
            "Akşama eriştik. Mülk Allah’ındır. Hamd Allah’a mahsustur. Tek olan Allah’tan başka ibadete layık ilah yoktur. O’nun ortağı yoktur. Mülk de hamd de O’nundur. O’nun her şeye gücü yeter. Rabbim, bu gecenin ve sonrasının hayrını Senden dilerim. Bu gecenin ve sonrasının şerrinden Sana sığınırım. Rabbim, tembellikten ve yaşlılığın sıkıntılarından Sana sığınırım. Rabbim, cehennem ve kabir azabından Sana sığınırım.",
        ),
        "evening_bika" to AzkarWording(
            "Senin sayende akşama eriştik",
            "Allah’ım, Senin sayende akşama erişir, Senin sayende yaşar ve ölürüz. Dirilişten sonra dönüşümüz Sanadır.",
        ),
        "evening_perfect_words" to AzkarWording(
            "Allah’ın kusursuz sözlerine sığınmak",
            "Yarattıklarının şerrinden Allah’ın kusursuz sözlerine sığınırım.",
        ),
    ),
    "az" to mapOf(
        "morning_kingdom" to AzkarWording(
            "Bu günün xeyrini diləmək",
            "Səhərə çıxdıq. Mülk Allaha məxsusdur. Həmd Allaha məxsusdur. Tək olan Allahdan başqa ibadətə layiq məbud yoxdur. Onun şəriki yoxdur. Mülk də, həmd də Onundur. O, hər şeyə qadirdir. Ey Rəbbim, bu günün və ondan sonrakı vaxtın xeyrini Səndən diləyir, şərindən Sənə sığınıram. Ey Rəbbim, tənbəllikdən və qocalığın çətinliklərindən Sənə sığınıram. Ey Rəbbim, Cəhənnəm və qəbir əzabından Sənə sığınıram.",
        ),
        "morning_bika" to AzkarWording(
            "Sənin sayəndə səhərə çıxdıq",
            "Allahım, Sənin sayəndə səhərə və axşama çıxır, Sənin sayəndə yaşayır və ölürük. Dirildikdən sonra Sənə qayıdacağıq.",
        ),
        "ikhlas" to AzkarWording(
            "İxlas surəsi",
            "Mərhəmətli və Rəhmli Allahın adı ilə.\nDe ki, O Allah Təkdir. Allah Səməddir. Hamı Ona möhtacdır, O isə heç kəsə möhtac deyil. O, nə doğmuş, nə də doğulmuşdur. Heç kəs Ona tay deyil.",
        ),
        "falaq" to AzkarWording(
            "Fələq surəsi",
            "Mərhəmətli və Rəhmli Allahın adı ilə.\nDe ki, yaratdıqlarının şərindən, çökdüyü zaman gecənin qaranlığının şərindən, düyünlərə üfürənlərin şərindən və həsəd apardığı zaman paxılın şərindən sübhün Rəbbinə sığınıram.",
        ),
        "nas" to AzkarWording(
            "Nas surəsi",
            "Mərhəmətli və Rəhmli Allahın adı ilə.\nDe ki, insanların qəlblərinə vəsvəsə verib sonra geri çəkilən, cinlərdən və insanlardan olan vəsvəsəçinin şərindən insanların Rəbbinə, insanların Hökmdarına, insanların Məbuduna sığınıram.",
        ),
        "sayyid_istighfar" to AzkarWording(
            "Seyyidül-istiğfar",
            "Allahım, Sən mənim Rəbbimsən. Səndən başqa ibadətə layiq məbud yoxdur. Məni Sən yaratdın, mən Sənin qulunam. Gücüm çatdığı qədər Sənə verdiyim əhdə və sözə sadiqəm. Etdiklərimin şərindən Sənə sığınıram. Mənə verdiyin nemətləri və öz günahımı etiraf edirəm. Məni bağışla, çünki günahları Səndən başqa bağışlayan yoxdur.",
        ),
        "bismillah_protection" to AzkarWording(
            "Allahın adı ilə",
            "Adı çəkiləndə yerdə və göydə heç bir şeyin zərər verə bilmədiyi Allahın adı ilə. O, hər şeyi Eşidəndir və Biləndir.",
        ),
        "subhanallah_100" to AzkarWording(
            "Təsbih və həmd",
            "Allah bütün nöqsanlardan uzaqdır və həmd Ona məxsusdur.",
        ),
        "morning_creation_praise" to AzkarWording(
            "Səhər təsbihi",
            "Yaratdıqlarının sayı, Öz razılığı, Ərşinin ağırlığı və sözlərinin mürəkkəbi qədər Allahı bütün nöqsanlardan uzaq tutur və Ona həmd edirəm.",
        ),
        "evening_kingdom" to AzkarWording(
            "Bu gecənin xeyrini diləmək",
            "Axşama çıxdıq. Mülk Allaha məxsusdur. Həmd Allaha məxsusdur. Tək olan Allahdan başqa ibadətə layiq məbud yoxdur. Onun şəriki yoxdur. Mülk də, həmd də Onundur. O, hər şeyə qadirdir. Ey Rəbbim, bu gecənin və ondan sonrakı vaxtın xeyrini Səndən diləyir, şərindən Sənə sığınıram. Ey Rəbbim, tənbəllikdən və qocalığın çətinliklərindən Sənə sığınıram. Ey Rəbbim, Cəhənnəm və qəbir əzabından Sənə sığınıram.",
        ),
        "evening_bika" to AzkarWording(
            "Sənin sayəndə axşama çıxdıq",
            "Allahım, Sənin sayəndə axşama çıxır, Sənin sayəndə yaşayır və ölürük. Dirildikdən sonra Sənə qayıdacağıq.",
        ),
        "evening_perfect_words" to AzkarWording(
            "Allahın kamil sözlərinə sığınmaq",
            "Yaratdıqlarının şərindən Allahın kamil sözlərinə sığınıram.",
        ),
    ),
    "uz" to mapOf(
        "morning_kingdom" to AzkarWording(
            "Bugungi kunning yaxshiligini so‘rash",
            "Tong ottirdik. Butun hukmronlik Allohnikidir. Hamd Allohga xosdir. Yagona Allohdan boshqa ibodatga loyiq zot yo‘q. Uning sherigi yo‘q. Hukmronlik ham, hamd ham Unikidir. U har narsaga qodir. Rabbim, Sendan shu kunning va undan keyingi vaqtning yaxshiligini so‘rayman, ularning yomonligidan Senga sig‘inaman. Rabbim, dangasalikdan va qarilik mashaqqatidan Senga sig‘inaman. Rabbim, do‘zax va qabr azobidan Senga sig‘inaman.",
        ),
        "morning_bika" to AzkarWording(
            "Sen tufayli tong ottirdik",
            "Allohim, Sen tufayli tong va kechga yetamiz, Sen tufayli yashaymiz va o‘lamiz. Qayta tirilgach, Senga qaytamiz.",
        ),
        "ikhlas" to AzkarWording(
            "Ixlos surasi",
            "Mehribon va rahmli Alloh nomi bilan.\nAyting, U Alloh yagonadir. Alloh Somaddir. Hamma Unga muhtoj, U esa hech kimga muhtoj emas. U tug‘magan va tug‘ilmagan. Hech kim Unga teng emas.",
        ),
        "falaq" to AzkarWording(
            "Falaq surasi",
            "Mehribon va rahmli Alloh nomi bilan.\nAyting, U yaratgan narsalarning yomonligidan, zulmat bosganda tunning yomonligidan, tugunlarga dam soluvchilarning yomonligidan va hasad qilgan paytida hasadgo‘yning yomonligidan tong Rabbiga sig‘inaman.",
        ),
        "nas" to AzkarWording(
            "Nos surasi",
            "Mehribon va rahmli Alloh nomi bilan.\nAyting, odamlar qalbiga vasvasa solib, ortga chekinadigan, jinlar va insonlardan bo‘lgan vasvasachining yomonligidan odamlarning Rabbiga, odamlarning Podshohiga, odamlarning Ilohiga sig‘inaman.",
        ),
        "sayyid_istighfar" to AzkarWording(
            "Sayyidul istig‘for",
            "Allohim, Sen mening Rabbimsan. Sendan boshqa ibodatga loyiq zot yo‘q. Meni Sen yaratding va men Sening bandangman. Kuchim yetganicha Senga bergan ahdim va va’damga sodiqman. Qilgan ishlarimning yomonligidan Senga sig‘inaman. Menga bergan ne’matlaringni va o‘z gunohimni tan olaman. Meni kechir, chunki gunohlarni Sendan boshqa hech kim kechirmaydi.",
        ),
        "bismillah_protection" to AzkarWording(
            "Alloh nomi bilan",
            "Nomi aytilganda yeru osmondagi hech narsa zarar yetkaza olmaydigan Alloh nomi bilan. U hamma narsani eshituvchi va biluvchidir.",
        ),
        "subhanallah_100" to AzkarWording(
            "Tasbih va hamd",
            "Alloh barcha nuqsonlardan pokdir va hamd Unga xosdir.",
        ),
        "morning_creation_praise" to AzkarWording(
            "Tonggi tasbih",
            "Allohga yaratganlarining sonicha, O‘zining roziligi miqdoricha, Arshining og‘irligicha va kalimalarining siyohicha tasbih va hamd aytaman.",
        ),
        "evening_kingdom" to AzkarWording(
            "Bu tunning yaxshiligini so‘rash",
            "Kechga yetdik. Butun hukmronlik Allohnikidir. Hamd Allohga xosdir. Yagona Allohdan boshqa ibodatga loyiq zot yo‘q. Uning sherigi yo‘q. Hukmronlik ham, hamd ham Unikidir. U har narsaga qodir. Rabbim, Sendan shu tunning va undan keyingi vaqtning yaxshiligini so‘rayman, ularning yomonligidan Senga sig‘inaman. Rabbim, dangasalikdan va qarilik mashaqqatidan Senga sig‘inaman. Rabbim, do‘zax va qabr azobidan Senga sig‘inaman.",
        ),
        "evening_bika" to AzkarWording(
            "Sen tufayli kechga yetdik",
            "Allohim, Sen tufayli kechga yetamiz, Sen tufayli yashaymiz va o‘lamiz. Qayta tirilgach, Senga qaytamiz.",
        ),
        "evening_perfect_words" to AzkarWording(
            "Allohning mukammal kalimalari bilan panoh so‘rash",
            "U yaratgan narsalarning yomonligidan Allohning mukammal kalimalari bilan panoh so‘rayman.",
        ),
    ),
    "tg" to mapOf(
        "morning_kingdom" to AzkarWording(
            "Дархости хайри имрӯз",
            "Ба субҳ расидем. Ҳамаи фармонравоӣ аз они Аллоҳ аст. Ситоиш аз они Аллоҳ аст. Ҷуз Аллоҳи ягона ҳеҷ маъбуди барҳақ нест. Ӯ шарике надорад. Фармонравоӣ ва ситоиш аз они Ӯст ва Ӯ бар ҳар чиз тавоност. Парвардигоро, аз Ту хайри ин рӯз ва замони баъд аз онро мехоҳам ва аз шарри онҳо ба Ту паноҳ мебарам. Парвардигоро, аз танбалӣ ва сахтиҳои пирӣ ба Ту паноҳ мебарам. Парвардигоро, аз азоби дӯзах ва қабр ба Ту паноҳ мебарам.",
        ),
        "morning_bika" to AzkarWording(
            "Бо лутфи Ту ба субҳ расидем",
            "Эй Аллоҳ, бо лутфи Ту ба субҳу шом мерасем, бо хости Ту зиндагӣ мекунем ва мемирем. Пас аз барангехта шудан ба сӯи Ту бозмегардем.",
        ),
        "ikhlas" to AzkarWording(
            "Сураи «Ихлос»",
            "Ба номи Аллоҳи Бахшояндаи Меҳрубон.\nБигӯ, Ӯ Аллоҳи ягона аст. Аллоҳ бениёз аст, ҳама ба Ӯ ниёз доранд. На зодааст ва на зода шудааст. Ҳеҷ кас ҳамтои Ӯ нест.",
        ),
        "falaq" to AzkarWording(
            "Сураи «Фалақ»",
            "Ба номи Аллоҳи Бахшояндаи Меҳрубон.\nБигӯ, ба Парвардигори субҳ паноҳ мебарам аз шарри он чи офаридааст, аз шарри торикии шаб, вақте ки фаро мерасад, аз шарри дамандагон ба гиреҳҳо ва аз шарри ҳасуд, вақте ки ҳасад меварзад.",
        ),
        "nas" to AzkarWording(
            "Сураи «Нос»",
            "Ба номи Аллоҳи Бахшояндаи Меҳрубон.\nБигӯ, ба Парвардигори мардум, Подшоҳи мардум, Маъбуди мардум паноҳ мебарам аз шарри васвасагари ақибнишин, ки дар синаҳои мардум васваса меандозад, хоҳ аз ҷинҳо бошад, хоҳ аз мардум.",
        ),
        "sayyid_istighfar" to AzkarWording(
            "Саййидул-истиғфор",
            "Эй Аллоҳ, Ту Парвардигори манӣ. Ҷуз Ту ҳеҷ маъбуди барҳақ нест. Ту маро офаридӣ ва ман бандаи Ту ҳастам. Ба қадри тавонам ба аҳду ваъдаи худ ба Ту вафодорам. Аз шарри он чи кардаам, ба Ту паноҳ мебарам. Ба неъматҳои Ту бар худ ва ба гуноҳи худ иқрор мекунам. Маро биёмурз, зеро ҷуз Ту касе гуноҳонро намеомурзад.",
        ),
        "bismillah_protection" to AzkarWording(
            "Ба номи Аллоҳ",
            "Ба номи Аллоҳ, ки бо зикри номи Ӯ ҳеҷ чиз дар замин ва осмон зарар намерасонад. Ӯ Шунавову Доност.",
        ),
        "subhanallah_100" to AzkarWording(
            "Тасбеҳ ва ҳамд",
            "Аллоҳ аз ҳар айб пок аст ва ситоиш аз они Ӯст.",
        ),
        "morning_creation_praise" to AzkarWording(
            "Тасбеҳи субҳ",
            "Аллоҳро ба шумораи офаридаҳояш, ба андозаи ризоияташ, ба вазни Аршаш ва ба миқдори сиёҳии калимаҳояш пок мешуморам ва Ӯро ситоиш мекунам.",
        ),
        "evening_kingdom" to AzkarWording(
            "Дархости хайри имшаб",
            "Ба шом расидем. Ҳамаи фармонравоӣ аз они Аллоҳ аст. Ситоиш аз они Аллоҳ аст. Ҷуз Аллоҳи ягона ҳеҷ маъбуди барҳақ нест. Ӯ шарике надорад. Фармонравоӣ ва ситоиш аз они Ӯст ва Ӯ бар ҳар чиз тавоност. Парвардигоро, аз Ту хайри ин шаб ва замони баъд аз онро мехоҳам ва аз шарри онҳо ба Ту паноҳ мебарам. Парвардигоро, аз танбалӣ ва сахтиҳои пирӣ ба Ту паноҳ мебарам. Парвардигоро, аз азоби дӯзах ва қабр ба Ту паноҳ мебарам.",
        ),
        "evening_bika" to AzkarWording(
            "Бо лутфи Ту ба шом расидем",
            "Эй Аллоҳ, бо лутфи Ту ба шом мерасем, бо хости Ту зиндагӣ мекунем ва мемирем. Пас аз барангехта шудан ба сӯи Ту бозмегардем.",
        ),
        "evening_perfect_words" to AzkarWording(
            "Паноҳ ба калимаҳои комили Аллоҳ",
            "Аз шарри он чи Ӯ офаридааст, ба калимаҳои комили Аллоҳ паноҳ мебарам.",
        ),
    ),
    "kk" to mapOf(
        "morning_kingdom" to AzkarWording(
            "Бүгінгі күннің жақсылығын тілеу",
            "Таңға жеттік. Билік түгелдей Аллаға тән. Барлық мақтау Аллаға тән. Жалғыз Алладан басқа құлшылыққа лайықты тәңір жоқ. Оның серігі жоқ. Билік те, мақтау да Оған тән. Оның барлық нәрсеге күші жетеді. Раббым, Сенен осы күннің және одан кейінгі уақыттың жақсылығын тілеймін, олардың жамандығынан Саған сиынамын. Раббым, жалқаулық пен қарттықтың қиындықтарынан Саған сиынамын. Раббым, тозақ пен қабір азабынан Саған сиынамын.",
        ),
        "morning_bika" to AzkarWording(
            "Сенің рақымыңмен таңға жеттік",
            "Уа, Алла, Сенің рақымыңмен таңға да, кешке де жетеміз. Сенің қалауыңмен өмір сүреміз және өлеміз. Қайта тірілген соң Саған ораламыз.",
        ),
        "ikhlas" to AzkarWording(
            "«Ықылас» сүресі",
            "Аса қамқор, ерекше мейірімді Алланың атымен.\nАйт, Ол Алла жалғыз. Алла ешкімге мұқтаж емес, барлығы Оған мұқтаж. Ол тумады да, туылмады да. Ешкім Оған тең емес.",
        ),
        "falaq" to AzkarWording(
            "«Фалақ» сүресі",
            "Аса қамқор, ерекше мейірімді Алланың атымен.\nАйт, Ол жаратқан нәрселердің кесірінен, қараңғылық басқан түннің кесірінен, түйіндерге үрлеушілердің кесірінен және күндеген кездегі күншілдің кесірінен таңның Раббысына сиынамын.",
        ),
        "nas" to AzkarWording(
            "«Нас» сүресі",
            "Аса қамқор, ерекше мейірімді Алланың атымен.\nАйт, адамдардың көкірегіне азғыру салып, кейін шегінетін, жындар мен адамдардан болған азғырушының кесірінен адамдардың Раббысына, адамдардың Патшасына, адамдардың Тәңіріне сиынамын.",
        ),
        "sayyid_istighfar" to AzkarWording(
            "Сәйидул-истиғфар",
            "Уа, Алла, Сен менің Раббымсың. Сенен басқа құлшылыққа лайықты тәңір жоқ. Мені Сен жараттың, мен Сенің құлыңмын. Шамам келгенше Саған берген сертім мен уәдеме адалмын. Істеген істерімнің жамандығынан Саған сиынамын. Маған берген нығметтеріңді де, өз күнәмді де мойындаймын. Мені кешір, өйткені күнәларды Сенен басқа ешкім кешірмейді.",
        ),
        "bismillah_protection" to AzkarWording(
            "Алланың атымен",
            "Есімі аталғанда жерде де, көкте де еш нәрсе зиян келтіре алмайтын Алланың атымен. Ол бәрін Естуші әрі Білуші.",
        ),
        "subhanallah_100" to AzkarWording(
            "Тәсбих пен мадақ",
            "Алла барлық кемшіліктен пәк, барша мақтау Оған тән.",
        ),
        "morning_creation_praise" to AzkarWording(
            "Таңғы тәсбих",
            "Алланы жаратқандарының санындай, Өз ризалығының мөлшеріндей, Аршысының салмағындай және сөздерін жазатын сияның мөлшеріндей пәктеп, мадақтаймын.",
        ),
        "evening_kingdom" to AzkarWording(
            "Осы түннің жақсылығын тілеу",
            "Кешке жеттік. Билік түгелдей Аллаға тән. Барлық мақтау Аллаға тән. Жалғыз Алладан басқа құлшылыққа лайықты тәңір жоқ. Оның серігі жоқ. Билік те, мақтау да Оған тән. Оның барлық нәрсеге күші жетеді. Раббым, Сенен осы түннің және одан кейінгі уақыттың жақсылығын тілеймін, олардың жамандығынан Саған сиынамын. Раббым, жалқаулық пен қарттықтың қиындықтарынан Саған сиынамын. Раббым, тозақ пен қабір азабынан Саған сиынамын.",
        ),
        "evening_bika" to AzkarWording(
            "Сенің рақымыңмен кешке жеттік",
            "Уа, Алла, Сенің рақымыңмен кешке жетеміз. Сенің қалауыңмен өмір сүреміз және өлеміз. Қайта тірілген соң Саған ораламыз.",
        ),
        "evening_perfect_words" to AzkarWording(
            "Алланың кемел сөздерімен пана тілеу",
            "Ол жаратқан нәрселердің жамандығынан Алланың кемел сөздерімен пана тілеймін.",
        ),
    ),
    "ky" to mapOf(
        "morning_kingdom" to AzkarWording(
            "Бүгүнкү күндүн жакшылыгын тилөө",
            "Таңга жеттик. Бүт бийлик Аллахка таандык. Бардык мактоо Аллахка таандык. Жалгыз Аллахтан башка сыйынууга татыктуу кудай жок. Анын шериги жок. Бийлик да, мактоо да Ага таандык. Анын бардык нерсеге күчү жетет. Раббим, Сенден ушул күндүн жана андан кийинки убакыттын жакшылыгын тилейм, алардын жамандыгынан Сага баш калкалайм. Раббим, жалкоолуктан жана карылыктын кыйынчылыктарынан Сага баш калкалайм. Раббим, тозоктун жана мүрзөнүн азабынан Сага баш калкалайм.",
        ),
        "morning_bika" to AzkarWording(
            "Сенин ырайымың менен таңга жеттик",
            "Оо, Аллах, Сенин ырайымың менен таңга жана кечке жетебиз, Сенин каалооң менен жашайбыз жана өлөбүз. Кайра тирилгенде Сага кайтабыз.",
        ),
        "ikhlas" to AzkarWording(
            "«Ихлас» сүрөсү",
            "Мээримдүү, Ырайымдуу Аллахтын аты менен.\nАйткын, Ал Аллах жалгыз. Аллах эч кимге муктаж эмес, баары Ага муктаж. Ал төрөгөн эмес жана төрөлгөн да эмес. Ага тең эч ким жок.",
        ),
        "falaq" to AzkarWording(
            "«Фалак» сүрөсү",
            "Мээримдүү, Ырайымдуу Аллахтын аты менен.\nАйткын, Ал жараткан нерселердин жамандыгынан, караңгылык каптаганда түндүн жамандыгынан, түйүндөргө үйлөгөндөрдүн жамандыгынан жана көрө албастык кылганда көрө албастын жамандыгынан таңдын Раббисине баш калкалайм.",
        ),
        "nas" to AzkarWording(
            "«Нас» сүрөсү",
            "Мээримдүү, Ырайымдуу Аллахтын аты менен.\nАйткын, адамдардын көкүрөгүнө азгырык салып, анан артка чегинген, жиндер менен адамдардын арасындагы азгыруучунун жамандыгынан адамдардын Раббисине, адамдардын Падышасына, адамдардын Кудайына баш калкалайм.",
        ),
        "sayyid_istighfar" to AzkarWording(
            "Саййидул-истигфар",
            "Оо, Аллах, Сен менин Раббимсиң. Сенден башка сыйынууга татыктуу кудай жок. Мени Сен жараттың, мен Сенин кулуңмун. Күчүм жетишинче Сага берген антыма жана убадама бекеммин. Кылган иштеримдин жамандыгынан Сага баш калкалайм. Мага берген жакшылыктарыңды жана өз күнөөмдү мойнума алам. Мени кечир, анткени күнөөлөрдү Сенден башка эч ким кечирбейт.",
        ),
        "bismillah_protection" to AzkarWording(
            "Аллахтын аты менен",
            "Аты аталганда жерде да, асманда да эч нерсе зыян келтире албаган Аллахтын аты менен. Ал баарын Угуучу жана Билүүчү.",
        ),
        "subhanallah_100" to AzkarWording(
            "Тасбих жана мактоо",
            "Аллах бардык кемчиликтен аруу, мактоо Ага таандык.",
        ),
        "morning_creation_praise" to AzkarWording(
            "Таңкы тасбих",
            "Аллахты жараткандарынын санындай, Өзүнүн ыраазылыгынын өлчөмүндөй, Аршынын салмагындай жана сөздөрүн жазган сыянын көлөмүндөй аруу деп даңктап, Ага мактоо айтам.",
        ),
        "evening_kingdom" to AzkarWording(
            "Бул түндүн жакшылыгын тилөө",
            "Кечке жеттик. Бүт бийлик Аллахка таандык. Бардык мактоо Аллахка таандык. Жалгыз Аллахтан башка сыйынууга татыктуу кудай жок. Анын шериги жок. Бийлик да, мактоо да Ага таандык. Анын бардык нерсеге күчү жетет. Раббим, Сенден ушул түндүн жана андан кийинки убакыттын жакшылыгын тилейм, алардын жамандыгынан Сага баш калкалайм. Раббим, жалкоолуктан жана карылыктын кыйынчылыктарынан Сага баш калкалайм. Раббим, тозоктун жана мүрзөнүн азабынан Сага баш калкалайм.",
        ),
        "evening_bika" to AzkarWording(
            "Сенин ырайымың менен кечке жеттик",
            "Оо, Аллах, Сенин ырайымың менен кечке жетебиз, Сенин каалооң менен жашайбыз жана өлөбүз. Кайра тирилгенде Сага кайтабыз.",
        ),
        "evening_perfect_words" to AzkarWording(
            "Аллахтын кемчиликсиз сөздөрү менен коргонуу",
            "Ал жараткан нерселердин жамандыгынан Аллахтын кемчиликсиз сөздөрү менен баш калкалайм.",
        ),
    ),
)
