import csv
import os


output_file = 'merged_all.csv'

def merge_directory(directory_path, output_file):
    with open(output_file, 'w', newline='') as outfile:
        writer = csv.writer(outfile)
        for filename in sorted(os.listdir(directory_path), reverse=True):
            with open(os.path.join(directory_path, filename), 'r') as infile:
                reader = csv.reader(infile)
                for row in reader:
                    writer.writerow(row)

merge_directory("runs/potential", "merged_potential.csv")
merge_directory("runs/all", "merged_all.csv")