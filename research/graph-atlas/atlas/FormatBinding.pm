package FormatBinding;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(format_types binding);

sub format_types {
    my %names;
    for my $line (@_) {
        while ($line =~ /\b(?:did not match expected format|[Cc]annot (?:construct|deserialize|instantiate)(?: instance of)?|[Nn]o suitable constructor found for)\s+["'\x60]?(?:[a-z]\w*\.)*([A-Z]\w*)\b/g) {
            $names{$1}=1;
        }
    }
    return sort keys %names;
}

sub binding {
    my ($type,$source)=@_;
    my @declarations=$source=~/\b(?:class|interface|record|enum)\s+(\w+)/g;
    return unless @declarations==1 && $declarations[0] eq $type;
    return unless $source =~ /^\s*import [\w.]+\.jackson\.annotation\.JsonCreator;/m;
    return unless $source =~ /^\s*import [\w.]+\.jackson\.annotation\.JsonProperty;/m;
    my @creators=$source=~/\@JsonCreator\b/g;
    return unless @creators==1;
    return unless $source =~ /^\h*\@JsonCreator\s+public\s+(\Q$type\E)\s*\(\s*(\w+)\s+(\w+)\s*\)\s*\{\s*this\.\3\s*=\s*\3\s*;\s*\}/m;
    my ($start,$end,$kind,$name)=($-[0],$+[0],$2,$3);
    return unless $source =~ /^\h*\@JsonProperty\([^\r\n()]+\)\s+private\s+final\s+\Q$kind\E\s+\Q$name\E\s*;/m;
    my ($before,$through)=map {scalar(()=substr($source,0,$_) =~ /\n/g)} ($start,$end);
    return ($before+1,$through+1);
}
1;
