#!/usr/bin/env python3
"""
Script to generate Key_List.csv and OSM_Ontology_map_features.csv from WorldKG_Ontology.ttl
"""
import re
from collections import defaultdict

def to_camel_case_class(word):
    """Convert word to CamelCase class name"""
    word = word.replace(':', '_')
    return ''.join(x.capitalize() or '_' for x in word.split('_'))

def to_camel_case_key(input_str):
    """Convert key to camelCase property name"""
    input_str = input_str.replace(':', '_')
    words = input_str.split('_')
    return words[0] + "".join(x.title() for x in words[1:])

def parse_ontology(ontology_file):
    """Parse the ontology file and extract mappings"""
    key_list = set()
    ontology_map = []
    
    with open(ontology_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        
        # Look for class definitions: wkgs:ClassName ...
        if line.startswith('wkgs:') and 'dcterms:source' in line:
            # Extract class name
            class_match = re.match(r'wkgs:(\w+)', line)
            if class_match:
                class_name = class_match.group(1)
                
                # Extract source URL
                source_match = re.search(r'<https://wiki\.openstreetmap\.org/wiki/([^>]+)>', line)
                if source_match:
                    source = source_match.group(1)
                    
                    # Check if it's a Tag (key=value) or Key (just key)
                    if source.startswith('Tag:'):
                        # Extract key=value from Tag:key=value
                        tag_part = source.replace('Tag:', '')
                        if '=' in tag_part:
                            key, value = tag_part.split('=', 1)
                            
                            # Generate camel case versions
                            camel_class = to_camel_case_class(value)
                            key_camel = to_camel_case_key(key)
                            appended_class = class_name
                            
                            # Add to ontology map
                            ontology_map.append({
                                'key': key,
                                'value': value,
                                'sameAsDB': '',  # Would need to parse owl:equivalentClass for this
                                'sameAsWiki': '',  # Would need to parse owl:equivalentClass for this
                                'camel': camel_class,
                                'keyCamel': key_camel,
                                'appendedClass': appended_class
                            })
                            
                            # Add key to key list
                            key_list.add(key)
                    elif source.startswith('Key:'):
                        # It's just a key (property), not a tag
                        key = source.replace('Key:', '')
                        key_list.add(key)
        
        i += 1
    
    return sorted(key_list), ontology_map

def main():
    ontology_file = 'WorldKG_Ontolgy.ttl'
    
    print("Parsing ontology file...")
    key_list, ontology_map = parse_ontology(ontology_file)
    
    print(f"Found {len(key_list)} unique keys")
    print(f"Found {len(ontology_map)} tag mappings")
    
    # Write Key_List.csv
    print("Writing Key_List.csv...")
    with open('Key_List.csv', 'w', encoding='utf-8') as f:
        f.write('key\n')
        for key in key_list:
            f.write(f'{key}\n')
    
    # Write OSM_Ontology_map_features.csv
    print("Writing OSM_Ontology_map_features.csv...")
    with open('OSM_Ontology_map_features.csv', 'w', encoding='utf-8') as f:
        f.write('key\tvalue\tsameAsDB\tsameAsWiki\tcamel\tkeyCamel\tappendedClass\n')
        for entry in ontology_map:
            f.write(f"{entry['key']}\t{entry['value']}\t{entry['sameAsDB']}\t{entry['sameAsWiki']}\t{entry['camel']}\t{entry['keyCamel']}\t{entry['appendedClass']}\n")
    
    print("Done! CSV files created.")

if __name__ == '__main__':
    main()
