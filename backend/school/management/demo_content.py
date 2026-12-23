"""Made-up names, homework and notices for the demo_school command."""

# Each group: girls, boys, family names.
NAMES = [
    ("Wanjiku Njeri Wambui Nyambura Wairimu Muthoni", "Kamau Njoroge Mwangi Kariuki Kimani Macharia",
     "Kamau Njoroge Mwangi Kariuki Kimani Macharia Githinji Waweru Ndungu Gitau"),
    ("Achieng Akinyi Atieno Adhiambo Awuor Anyango", "Otieno Ochieng Odhiambo Omondi Onyango Okoth",
     "Otieno Ochieng Odhiambo Omondi Onyango Okoth Ouma Owino Ogola Oduor"),
    ("Chebet Cherono Jepkosgei Chepngetich Jerop Chelimo", "Kiprono Kipchumba Kibet Kiplagat Cheruiyot Kiprop",
     "Kiprono Koech Kibet Rotich Cheruiyot Langat Korir Bett Sang Chepkwony"),
    ("Nafula Nekesa Naliaka Khavetsa Ayuma Nanjala", "Wafula Barasa Wekesa Simiyu Shikuku Juma",
     "Wafula Barasa Wekesa Simiyu Shikuku Wanyama Makokha Khaemba Mukhwana Were"),
    ("Mwende Kanini Mumbua Ndinda Syokau Nduku", "Mutua Musyoka Kioko Mutiso Muli Kilonzo",
     "Mutua Musyoka Kioko Mutiso Muli Ndeti Kimeu Nzioka Maingi Muthama"),
    ("Amina Fatuma Halima Zainab Mwanaisha Khadija", "Hassan Ali Yusuf Abdi Omar Salim",
     "Hassan Ali Yusuf Abdi Omar Salim Mohamed Bakari Juma Said"),
    ("Kemunto Moraa Kerubo Nyaboke Bosibori Kwamboka", "Nyaribo Mogaka Onsongo Ombati Momanyi Nyakundi",
     "Nyaribo Mogaka Onsongo Ombati Momanyi Nyakundi Ongeri Mokaya Bosire Ondieki"),
]
GIRLS = ("Faith Grace Mercy Joy Esther Mary Ruth Sharon Diana Purity Naomi Lilian Brenda Cynthia "
         "Stacy Abigail Tracy Winnie Ivy Hope").split()
BOYS = ("Brian Kevin Dennis Victor Samuel Daniel Joseph Peter James Collins Ian Felix Elvis Moses "
        "Caleb Allan Edwin Mark Trevor Emmanuel").split()

LOWER = ("English", "Kiswahili", "Mathematics", "Religious Education", "Creative Arts")
UPPER = LOWER + ("Science and Technology", "Social Studies", "Agriculture")
JUNIOR = LOWER + ("Integrated Science", "Social Studies", "Agriculture", "Pre-Technical Studies")

# subject: [(title, instructions, a child's answer)]
LOWER_WORK = {
    "English": [
        ("Naming words", "Write five naming words for things in your kitchen.", "cup, plate, spoon, sufuria, knife"),
        ("My family", "Write four sentences about your family.", "I have one brother. My mother is kind. My father grows maize. I love my family."),
        ("Opposites", "Write the opposite of: big, hot, tall, happy.", "small, cold, short, sad"),
    ],
    "Kiswahili": [
        ("Wanyama wa nyumbani", "Andika majina ya wanyama watano wa nyumbani.", "ng'ombe, mbuzi, kuku, paka, mbwa"),
        ("Rangi", "Andika rangi nne unazozijua.", "nyekundu, nyeupe, kijani, nyeusi"),
        ("Siku za wiki", "Andika siku za wiki kwa mpangilio.", "Jumatatu, Jumanne, Jumatano, Alhamisi, Ijumaa, Jumamosi, Jumapili"),
    ],
    "Mathematics": [
        ("Adding up to 50", "Work out: 12 + 7, 21 + 9, 34 + 15.", "19, 30, 49"),
        ("Shapes around us", "Name three things at home that are circles and three that are rectangles.", "Circles: plate, coin, wheel. Rectangles: door, book, table."),
        ("Taking away", "Work out: 18 - 5, 30 - 12, 45 - 20.", "13, 18, 25"),
    ],
    "Religious Education": [
        ("Helping others", "Write three ways you can help someone at home.", "Washing plates, fetching water and looking after the baby."),
        ("Saying thank you", "Who do you want to thank this week? Write why.", "I thank my teacher because she taught me to read."),
    ],
    "Creative Arts": [
        ("Leaf patterns", "Collect three leaves, trace them and colour your pattern.", "I traced a mango leaf, a guava leaf and a grass leaf."),
        ("A song I like", "Which song do you like to sing? Clap the beat for someone at home.", "I clapped for my grandmother and she danced."),
    ],
}
UPPER_WORK = {
    "English": [
        ("A visit to the market", "Write a composition of about 120 words on a visit to the market.", "Last Saturday my aunt and I went to the market. It was very busy. We bought tomatoes, onions and sukuma wiki. A man was selling honey and he let me taste some."),
        ("Past tense", "Write in the past tense: I go home. She eats lunch. They run fast.", "I went home. She ate lunch. They ran fast."),
        ("Reading aloud", "Read any story at home, then write what it was about in five sentences.", "The story was about a hare who tricked a hyena. The hyena wanted the food. The hare told him to wait by the river. He waited all day. The hare ate everything."),
    ],
    "Kiswahili": [
        ("Insha: Siku ya michezo", "Andika insha fupi kuhusu siku ya michezo shuleni.", "Siku ya michezo ilikuwa ya furaha sana. Wanafunzi walikimbia na kuruka. Darasa letu lilipata nafasi ya pili."),
        ("Methali", "Andika methali tatu na maana yake.", "Haraka haraka haina baraka. Umoja ni nguvu. Mvumilivu hula mbivu."),
        ("Umoja na wingi", "Andika wingi wa: mtoto, kitabu, mti, jicho.", "watoto, vitabu, miti, macho"),
    ],
    "Mathematics": [
        ("Fractions", "Work out: 1/4 + 2/4, 3/5 - 1/5, 1/2 of 60.", "3/4, 2/5, 30"),
        ("Area of rectangles", "A garden is 12 m long and 8 m wide. Find its area and its perimeter.", "Area = 96 square metres. Perimeter = 40 m."),
        ("Percentages", "A shirt costs KES 800. Find 10% of the price, then the price after a 10% discount.", "10% is KES 80. The new price is KES 720."),
        ("Time and distance", "A matatu travels 90 km in 2 hours. What is its average speed?", "45 km per hour"),
    ],
    "Religious Education": [
        ("Honesty", "Write about a time when it was hard to tell the truth. What did you learn?", "I broke a cup and I was afraid. I told my mother and she forgave me. I learnt that truth is better."),
        ("Caring for creation", "Write four ways our class can care for the environment.", "Plant trees, pick up litter, save water and stop burning plastic."),
    ],
    "Creative Arts": [
        ("Beadwork design", "Draw a beadwork pattern with at least three colours. Explain your colours.", "I used red, white and black because they are in our flag."),
        ("Home-made instrument", "Make an instrument from things you no longer need. Describe how it makes sound.", "I made a shaker from a bottle and beans. It makes sound when the beans hit the sides."),
    ],
    "Science and Technology": [
        ("Parts of a plant", "Draw a plant and label the roots, stem, leaves and flower. Say what each part does.", "Roots take in water. The stem carries it. Leaves make food. The flower makes seeds."),
        ("Saving water", "List five ways to save water at home.", "Close taps, reuse washing water, harvest rain, repair leaks and use a basin."),
    ],
    "Integrated Science": [
        ("States of matter", "Give two examples each of a solid, a liquid and a gas.", "Solid: stone, wood. Liquid: water, milk. Gas: oxygen, steam."),
        ("Mixtures", "How would you separate salt from sand? Write the steps.", "Add water and stir. Filter out the sand. Heat the water until only salt is left."),
    ],
    "Social Studies": [
        ("Our county", "Name your county and three economic activities people do there.", "People in our county do farming, trade and tourism."),
        ("Reading a map", "Draw a map of the way from home to school with a key.", "I drew the road, the shops, the church and the river with a key."),
    ],
    "Agriculture": [
        ("Making compost", "Write the steps for making a compost heap.", "Dig a shallow hole. Add dry leaves, kitchen waste and soil in layers. Water it. Turn it after some weeks."),
        ("A kitchen garden", "Which three vegetables would you plant at home? Say why.", "Sukuma wiki, spinach and onions because we use them every day."),
    ],
    "Pre-Technical Studies": [
        ("Workshop safety", "List five safety rules for a workshop.", "Wear shoes, tie long hair, don't run, keep tools in place and tell the teacher about broken tools."),
        ("Measuring tools", "Name three measuring tools and what each one measures.", "A ruler for length, a protractor for angles and a weighing scale for mass."),
    ],
}

PRAISE = ["Excellent work!", "Very good. Keep it up.", "Neat and clear work."]
OKAY = ["Good try. Check your second answer.", "You are improving. Add more detail.", "Good. Take care with spelling."]
WEAK = ["Please see me so we can go through this together.", "Read the question again and try once more."]

NOTES = {
    "absent": ["", "", "No message from home", "Travelled with family"],
    "excused": ["Sick", "Hospital visit", "Family function"],
    "late": ["", "", "Heavy rain", "Matatu delay"],
}

NOTICES = [
    ("Parents' meeting", "All parents are invited to the class meetings on Friday at 2:00 pm.", "parents"),
    ("Staff briefing", "Please enter all End Term marks before Thursday's staff briefing.", "staff"),
    ("Fee balances", "Kindly clear any balance before the term closes. Use the learner's admission number when paying.", "parents"),
    ("Music festival", "Our choir has reached the county finals. Well done to the learners and their teachers!", "everyone"),
    ("Sweaters", "Mornings are cold. Please send learners with a school sweater marked with their name.", "parents"),
    ("Sports day", "Sports day practice starts at 3:30 pm on the main field.", "everyone"),
]

CHATS = [
    ("How do I start this one?", "Good question! Read it slowly first. What is it asking you to find?"),
    ("I don't understand the second part", "That part can be tricky. Which words in it are new to you?"),
    ("Is my first answer right?", "You used the right steps. Check the last one again. What do you get this time?"),
    ("just tell me the answer", "I can't give the answer, but I can help you find it. What do you already know?"),
]
