"""
Constants and business logic rules for Thinkerbell.
"""

# Fee-Deliverable Coherence Logic
FEE_LOGIC = {
    "simple": {  # 1-2 posts, basic content
        "fee_range": (1500, 8000),
        "deliverables": ["1-2 posts", "stories", "single video"]
    },
    "medium": {  # Multi-platform, some exclusivity
        "fee_range": (8000, 18000), 
        "deliverables": ["3-5 posts", "interviews", "events", "multi-platform"]
    },
    "premium": { # Major campaigns, high exclusivity
        "fee_range": (18000, 35000),
        "deliverables": ["shoots", "TV appearances", "long exclusivity", "major events"]
    }
}

# Industry-Brand Alignment
INDUSTRY_COHERENCE = {
    "fashion": {
        "brands": ["Cotton On", "Country Road", "David Jones", "Myer", "Witchery", "Portmans", "Sportsgirl"],
        "products": ["spring collection", "winter range", "accessories", "limited edition"],
        "exclusivity_scope": ["fashion brands", "retail competitors"],
        "typical_influencers": ["fashion", "lifestyle", "beauty"]
    },
    "food": {
        "brands": ["Woolworths", "Coles", "Queen Fine Foods", "Boost Juice", "Guzman y Gomez", "Mad Mex"],
        "products": ["new product launch", "seasonal campaign", "recipe content", "food range"],
        "exclusivity_scope": ["grocery competitors", "food brands"],
        "typical_influencers": ["food", "cooking", "family lifestyle"]
    },
    "tech": {
        "brands": ["JB Hi-Fi", "Harvey Norman", "Officeworks", "Telstra", "Commonwealth Bank", "Qantas"],
        "products": ["product launch", "tech review", "digital services", "app promotion"],
        "exclusivity_scope": ["tech competitors", "digital services"],
        "typical_influencers": ["tech", "lifestyle", "business"]
    },
    "home": {
        "brands": ["Bunnings", "IKEA", "Freedom", "Adairs", "Bed Bath N' Table", "Pillow Talk"],
        "products": ["product launch", "DIY series", "home tips", "decor range"],
        "exclusivity_scope": ["home improvement", "furniture competitors"],
        "typical_influencers": ["home", "lifestyle", "DIY"]
    },
    "beauty": {
        "brands": ["Chemist Warehouse", "Priceline", "Sephora", "Mecca", "Lush"],
        "products": ["product launch", "beauty tips", "skincare routine", "makeup collection"],
        "exclusivity_scope": ["beauty competitors", "skincare brands"],
        "typical_influencers": ["beauty", "skincare", "makeup"]
    },
    "automotive": {
        "brands": ["Supercheap Auto", "Autobarn", "Repco"],
        "products": ["product launch", "travel series", "adventure content", "car accessories"],
        "exclusivity_scope": ["automotive competitors", "car brands"],
        "typical_influencers": ["automotive", "travel", "adventure"]
    }
}

# Quality Metrics
QUALITY_METRICS = {
    "business_logic_pass_rate": 0.85,    # 85% pass business rules
    "semantic_coherence_avg": 0.73,      # Average coherence score  
    "manual_review_quality": 0.91,       # Human validation score
    "generation_efficiency": 0.68        # Samples that pass all filters
}

# Australian Brands by Industry
AUSTRALIAN_BRANDS = {
    "fashion": ["Cotton On", "Country Road", "David Jones", "Myer", "Witchery", "Portmans", "Sportsgirl"],
    "food": ["Woolworths", "Coles", "Queen Fine Foods", "Boost Juice", "Guzman y Gomez", "Mad Mex"],
    "tech": ["JB Hi-Fi", "Harvey Norman", "Officeworks", "Telstra", "Commonwealth Bank", "Qantas"],
    "home": ["Bunnings", "IKEA", "Freedom", "Adairs", "Bed Bath N' Table", "Pillow Talk"],
    "beauty": ["Chemist Warehouse", "Priceline", "Sephora", "Mecca", "Lush"],
    "automotive": ["Supercheap Auto", "Autobarn", "Repco"]
}

# Deliverables by Complexity
DELIVERABLES = {
    "simple": [
        "1-2 Instagram posts",
        "3-5 Instagram stories", 
        "1 TikTok video",
        "1 YouTube short",
        "1 blog post"
    ],
    "medium": [
        "3-5 multi-platform posts",
        "Instagram Reels",
        "YouTube video",
        "Interview content",
        "Event coverage",
        "Photography session"
    ],
    "premium": [
        "Professional photo shoot",
        "TV appearance",
        "Brand ambassador content",
        "Major event coverage",
        "Long-form video content",
        "Exclusive content series"
    ]
}

# Campaign Types by Industry
CAMPAIGN_TYPES = {
    "fashion": ["Spring Collection Launch", "Winter Range", "Limited Edition", "Accessories Campaign"],
    "food": ["Product Launch", "Seasonal Campaign", "Recipe Series", "Food Range Launch"],
    "tech": ["Product Launch", "Tech Review", "Digital Services", "App Promotion"],
    "home": ["Product Launch", "DIY Series", "Home Tips", "Decor Range"],
    "beauty": ["Product Launch", "Beauty Tips", "Skincare Routine", "Makeup Collection"],
    "automotive": ["Product Launch", "Travel Series", "Adventure Content", "Car Accessories"]
}

# Fee Tiers
FEE_TIERS = {
    "micro": {"range": (1500, 5000), "description": "Simple campaigns"},
    "mid": {"range": (5000, 15000), "description": "Medium complexity"},
    "premium": {"range": (15000, 35000), "description": "Major campaigns"}
}

# Complexity Levels
COMPLEXITY_LEVELS = {
    "simple": "Clean, structured text with clear information",
    "medium": "Some noise, incomplete information, variations", 
    "complex": "Typos, abbreviations, mixed formatting, Australian colloquialisms"
} 