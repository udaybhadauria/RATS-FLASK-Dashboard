"""
WFO Parser - Parse WFO validation report format
Extracts summary, stages, and LAN Client validation results
"""
import re

class WFOParser:
    def parse_wfo_log(self, content):
        """Parse WFO validation report format"""
        try:
            # Extract summary table
            summary = self.extract_summary(content)
            
            # Extract stages with details
            stages = self.extract_stages(content)
            
            # Extract LAN client validations
            lan_validations = self.extract_lan_validations(content)
            
            # Extract device model from image name
            device_model = self.extract_device_model(content)
            
            # Extract branch (sprint vs stable)
            branch = self.extract_branch(content)
            
            # Calculate overall pass rate
            pass_count = sum(1 for stage in summary if stage.get('result', '').upper() == 'PASS')
            total_stages = len(summary)
            pass_rate = (pass_count / total_stages * 100) if total_stages > 0 else 0
            
            return {
                'summary': summary,
                'stages': stages,
                'lan_validations': lan_validations,
                'passRate': round(pass_rate, 1),
                'totalStages': total_stages,
                'passedStages': pass_count,
                'failedStages': total_stages - pass_count,
                'device_model': device_model,
                'branch': branch
            }
        
        except Exception as e:
            print(f'❌ WFO Parse error: {str(e)}')
            return None
    
    def extract_summary(self, content):
        """Extract summary table"""
        try:
            # Find summary section
            summary_match = re.search(
                r'## Summary\s*\n\s*\+.*?\+\s*\n\s*\|(.*?)\n.*?\+\s*\n(.*?)\+\s*\n',
                content,
                re.DOTALL
            )
            
            if not summary_match:
                return []
            
            # Parse header and data rows
            summary = []
            lines = content.split('\n')
            in_summary = False
            
            for line in lines:
                if '## Summary' in line:
                    in_summary = True
                    continue
                
                if in_summary and line.startswith('|'):
                    # Skip separator and header lines
                    if '---' in line or 'Stage' in line or '+' in line:
                        continue
                    
                    # Parse data row
                    parts = [p.strip() for p in line.split('|')[1:-1]]
                    if len(parts) >= 3:
                        summary.append({
                            'stage': parts[0],
                            'status': parts[1],
                            'result': parts[2]
                        })
                
                if in_summary and line.strip().startswith('---'):
                    in_summary = False
            
            return summary
        
        except Exception as e:
            print(f'Error extracting summary: {str(e)}')
            return []
    
    def extract_stages(self, content):
        """Extract detailed stage information"""
        try:
            stages = {}
            
            # Find all phase sections (Phase 1, Phase 2, etc.)
            phase_pattern = r'## (Phase \d+ - [^\(]+)\(([A-Z]+)\)'
            
            for match in re.finditer(phase_pattern, content):
                phase_name = match.group(1).strip()
                phase_result = match.group(2)
                
                stages[phase_name] = {
                    'result': phase_result,
                    'checks': []
                }
            
            return stages
        
        except Exception as e:
            print(f'Error extracting stages: {str(e)}')
            return {}
    
    def extract_lan_validations(self, content):
        """Extract LAN Client Validation sections"""
        try:
            validations = {}
            
            # Find all LAN Client Validation sections
            pattern = r'### LAN Client Validation[^\n]*\n(.*?)(?=### |---|\Z)'
            
            for match in re.finditer(pattern, content, re.DOTALL):
                section = match.group(1)
                
                # Extract the context (which phase this validation belongs to)
                phase_context = 'Unknown'
                checks = []
                
                # Parse table rows
                lines = section.split('\n')
                for line in lines:
                    if line.startswith('|') and 'Check' not in line and '+' not in line and '---' not in line:
                        parts = [p.strip() for p in line.split('|')[1:-1]]
                        if len(parts) >= 3:
                            checks.append({
                                'check': parts[0],
                                'value': parts[1] if len(parts) > 1 else '',
                                'result': parts[2] if len(parts) > 2 else 'UNKNOWN'
                            })
                
                # Store by phase
                if checks:
                    key = f'LAN Client Validation (Phase {len(validations) + 1})'
                    validations[key] = checks
            
            return validations
        
        except Exception as e:
            print(f'Error extracting LAN validations: {str(e)}')
            return {}
    
    def extract_cm_mac(self, content):
        """Extract CM MAC from WFO report"""
        try:
            match = re.search(r'CM MAC\s*:\s*([0-9A-Fa-f:]+)', content)
            if match:
                return match.group(1).strip()
        except:
            pass
        return None
    
    def extract_overall_result(self, content):
        """Extract overall pass/fail result"""
        try:
            match = re.search(r'\|\s*Overall Result\s*\|\s*([A-Z]+)\s*\|\s*([A-Z]+)\s*\|', content)
            if match:
                return match.group(2).strip()  # Return Result column
        except:
            pass
        return 'UNKNOWN'
    
    def extract_device_model(self, content):
        """Extract device model from XB Firmware in Phase 1 - Device Readiness section
        Example: | XB Firmware | CGM4981COM_DEV_stable2_20260818231219sdy_NG | PASS |
        Returns: CGM4981COM (first part before underscore)
        
        Sprint build: CGM4981COM_DEV_26Q3_sprint_20260818230754sdy_NG
        Stable build: CGM4981COM_DEV_stable2_20260818231219sdy_NG
        Both return: CGM4981COM
        """
        try:
            # Find XB Firmware value in the XB Checks table
            # Pattern: | XB Firmware | <firmware_value> | RESULT |
            match = re.search(
                r'\| XB Firmware\s*\|\s*([A-Z0-9_]+)\s*\|',
                content
            )
            
            if match:
                firmware_value = match.group(1).strip()
                # Extract model: everything before the first underscore
                # e.g., "CGM4981COM_DEV_stable2_..." -> "CGM4981COM"
                model = firmware_value.split('_')[0].upper()
                
                # Validate it looks like a model code (typically 6+ chars, starts with letter)
                if model and len(model) >= 6 and model[0].isalpha():
                    return model
            
            return 'Unknown'
            
        except Exception as e:
            return 'Unknown'
    
    def extract_branch(self, content):
        """Extract build branch from XB Firmware firmware string
        Example: CGM4981COM_DEV_26Q3_sprint_20260818230754sdy_NG -> sprint
        Example: CGM4981COM_DEV_stable2_20260818231219sdy_NG -> stable
        
        Returns: 'sprint', 'stable', or 'Unknown'
        """
        try:
            # Find XB Firmware value
            match = re.search(
                r'\| XB Firmware\s*\|\s*([A-Z0-9_]+)\s*\|',
                content
            )
            
            if match:
                firmware_value = match.group(1).strip()
                
                # Check for sprint build
                if 'sprint' in firmware_value.lower():
                    return 'sprint'
                
                # Check for stable build
                if 'stable' in firmware_value.lower():
                    return 'stable'
            
            return 'Unknown'
            
        except Exception as e:
            return 'Unknown'
