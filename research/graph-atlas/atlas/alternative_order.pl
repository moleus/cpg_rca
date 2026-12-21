use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use WrappedFrames qw(body framed repaired);

# Read exactly the pinned descriptions and apply the existing eligibility checks.
# Count recognized frames in description order, across all blocks in the report.
require "$FindBin::Bin/caller_lines.pl";
sub ordered {
    my ($raw) = @_;
    my ($text,$steps) = repaired(body($raw));
    my %joined;
    for my $s (@$steps) { $joined{$_}=1 for ($s->[0]+1)..$s->[1] }
    my ($prev,@entries);
    my $frames=0;
    my @lines=split /\n/,$text;
    for my $i (0..$#lines) {
        next if $joined{$i};
        my @points=$lines[$i]=~/^\s*at\s+/ ? framed($lines[$i]) : ();
        if (@points!=1) { undef $prev; next }
        ++$frames;
        my ($stem,$name,$line)=@{$points[0]};
        if (defined $prev && length($prev) && length($name) && length($stem) && $line>0 && $line<2**31) {
            push @entries,[$stem,$name,int($line),$prev,$frames];
        }
        $prev=$lines[$i]=~/\.<init>\s*\(/ ? '<init>' : $name;
    }
    # The original reader retains only the first four fields of a tuple.
    for my $v (@entries) {
        my $ordinal = pop @$v;
        $v->[3] = join("\t", $v->[3], $ordinal, $frames);
    }
    return @entries;
}
sub emit_order {
    my ($out)=@_;
    print "issue\tstem\tcaller\tline\tcallee\tordinal\tframes\n";
    for my $key (sort keys %$out) {
        die "repeated ordinal" unless $out->{$key}==1;
        print "$key\n";
    }
}
{
    no warnings qw(once redefine);
    local *main::adjacent=\&ordered;
    local *main::write_lines=\&emit_order;
    main::run(@ARGV);
}
