"""
Device Results Parser - Parse RATS_RESULTS_*.log files
"""
import re
import json

class DeviceResultsParser:
    def parse_device_results_log(self, content):
        """Parse RATS_RESULTS log format"""
        try:
            lines = content.strip().split('\n')
            
            header = {}
            results_list = []
            summary = {}
            
            in_header = True
            
            for line in lines:
                line = line.strip()
                
                if not line:
                    continue
                
                # Parse header
                if in_header:
                    lower_line = line.lower()
                    if lower_line.startswith(('generatedat:', 'generated at:')):
                        header['generatedAt'] = line.split(':', 1)[1].strip()
                    elif lower_line.startswith('device:'):
                        header['device'] = line.split(':', 1)[1].strip()
                    elif lower_line.startswith(('mac:', 'mac address:')):
                        header['mac'] = line.split(':', 1)[1].strip()
                    elif lower_line.startswith('model:'):
                        header['model'] = line.split(':', 1)[1].strip()
                    elif lower_line.startswith('channel:'):
                        header['channel'] = line.split(':', 1)[1].strip()
                    elif lower_line.startswith(('buildname:', 'build name:')):
                        header['buildName'] = line.split(':', 1)[1].strip()
                    elif line.startswith('RESULT_JSON'):
                        in_header = False
                
                # Parse results
                if line.startswith('RESULT_JSON'):
                    try:
                        json_str = line.replace('RESULT_JSON:', '', 1).strip()
                        result = json.loads(json_str)
                        result.setdefault('testId', result.get('Test_ID'))
                        result.setdefault('testName', result.get('Test_Name'))
                        result.setdefault('status', result.get('Status'))
                        result.setdefault('description', result.get('Description'))
                        results_list.append(result)
                    except:
                        pass
                
                # Parse summary
                total_match = re.match(r'(?:totalCases|total test cases):\s*(\d+)', line, re.IGNORECASE)
                passed_match = re.search(r'\bpassed:\s*(\d+)', line, re.IGNORECASE)
                failed_match = re.search(r'(?:failedError|failed(?:/error)?):\s*(\d+)', line, re.IGNORECASE)
                if total_match:
                    summary['totalCases'] = int(total_match.group(1))
                if passed_match:
                    summary['passed'] = int(passed_match.group(1))
                if failed_match:
                    summary['failedError'] = int(failed_match.group(1))
            
            # Calculate pass rate
            pass_rate = 0
            if summary.get('totalCases', 0) > 0:
                pass_rate = (summary.get('passed', 0) / summary['totalCases']) * 100
            
            return {
                'header': header,
                'results': results_list,
                'summary': summary,
                'passRate': round(pass_rate, 1)
            }
        
        except Exception as e:
            print(f'❌ Parse error: {str(e)}')
            return None
    
    def extract_metadata_from_filename(self, filename):
        """Extract metadata from filename - supports multiple formats"""
        try:
            # Try RATS_RESULTS format: RATS_RESULTS_<MAC>_<MODEL>_<DATE>.log
            pattern = r'RATS_RESULTS_([A-F0-9]+)_([A-Z0-9]+)_(\d{8})\.log'
            match = re.match(pattern, filename, re.IGNORECASE)
            
            if match:
                mac = match.group(1)
                model = match.group(2)
                date_str = match.group(3)
                
                # Format MAC
                mac_formatted = ':'.join([mac[i:i+2] for i in range(0, len(mac), 2)])
                
                # Format date
                date_formatted = f'{date_str[0:4]}-{date_str[4:6]}-{date_str[6:8]}'
                
                return {
                    'mac': mac,
                    'macFormatted': mac_formatted,
                    'model': model,
                    'date': date_formatted
                }

            # Try model/date format: <MODEL>_<DATE>_rats_results.log
            pattern = r'([A-Z0-9]+)_(\d{8})_rats_results\.log'
            match = re.fullmatch(pattern, filename, re.IGNORECASE)

            if match:
                model = match.group(1).upper()
                date_str = match.group(2)
                date_formatted = f'{date_str[0:4]}-{date_str[4:6]}-{date_str[6:8]}'
                return {
                    'mac': 'UNKNOWN',
                    'macFormatted': 'UNKNOWN',
                    'model': model,
                    'date': date_formatted,
                    'fileType': 'RATS_RESULTS'
                }
            
            # Try WFO format: WFO_Sprint_<MAC>_<DATE>_<TIME>.log
            pattern = r'WFO_Sprint_([A-F0-9]+)_(\d{8})_(\d{6})\.log'
            match = re.match(pattern, filename, re.IGNORECASE)
            
            if match:
                mac = match.group(1)
                date_str = match.group(2)
                time_str = match.group(3)
                
                # Format MAC
                mac_formatted = ':'.join([mac[i:i+2] for i in range(0, len(mac), 2)])
                
                # Format date
                date_formatted = f'{date_str[0:4]}-{date_str[4:6]}-{date_str[6:8]}'
                
                # Format time
                time_formatted = f'{time_str[0:2]}:{time_str[2:4]}:{time_str[4:6]}'
                
                return {
                    'mac': mac,
                    'macFormatted': mac_formatted,
                    'model': 'WFO',
                    'date': date_formatted,
                    'time': time_formatted,
                    'fileType': 'WFO'
                }
            
            # Try Automatics format: Automatics_<MAC>_<MODEL>_<DATE>.log or similar
            pattern = r'Automatics_([A-F0-9]+)_([A-Z0-9]+)_(\d{8})'
            match = re.search(pattern, filename, re.IGNORECASE)
            
            if match:
                mac = match.group(1)
                model = match.group(2)
                date_str = match.group(3)
                
                # Format MAC
                mac_formatted = ':'.join([mac[i:i+2] for i in range(0, len(mac), 2)])
                
                # Format date
                date_formatted = f'{date_str[0:4]}-{date_str[4:6]}-{date_str[6:8]}'
                
                return {
                    'mac': mac,
                    'macFormatted': mac_formatted,
                    'model': model,
                    'date': date_formatted,
                    'fileType': 'Automatics'
                }
            
            # Fallback: Try to extract basic info from any filename
            print(f'⚠️  Could not parse filename format: {filename}')
            return {
                'mac': 'UNKNOWN',
                'macFormatted': 'UNKNOWN',
                'model': 'UNKNOWN',
                'date': 'UNKNOWN'
            }
        
        except Exception as e:
            print(f'⚠️  Extract error: {str(e)}')
            return None
