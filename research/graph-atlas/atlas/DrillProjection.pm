package DrillProjection;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(compare_plan projection_report);

sub refs {
    my ($op)=@_;
    return unless $op=~/\Arel#\d+:LogicalProject(?:\.[\w.\[\]()]*)?\(input=rel#\d+:[\w.#\[\]()-]+,([^()]*)\)\z/;
    my @out;
    for my $item (split /,/,$1,-1) {
        return unless $item=~/\A[\w.*\$]+=\$(\d{1,9})\z/;
        push @out,0+$1;
    }
    return @out;
}
sub compare_plan {
    my ($outer,$inner)=@_;
    my @want=refs($outer);
    my @source=refs($inner);
    return unless @want && @source;
    my @bad=grep { $_>=@source } @want;
    return {width=>scalar @source,columns=>\@want,source=>\@source,bad=>\@bad};
}
sub projection_report {
    my ($text)=@_;
    my %stats=map {$_=>0} qw(lines decoded outside paired);
    my @events;
    for my $line (split /\r?\n/,$text) {
        next unless $line=~/Error while applying rule \w*MergeProjectRule\b.*?args \[(.+)\]\s*$/;
        my $args=$1;
        ++$stats{lines};
        next unless $args=~/\A(.+?\)),\s*(rel#.+\))\z/;
        my $pair=compare_plan($1,$2) or next;
        ++$stats{decoded};
        next unless @{$pair->{bad}};
        ++$stats{outside};
        for my $i (@{$pair->{bad}}) {
            my $size=$pair->{width};
            next unless $text=~/\bIndexOutOfBoundsException:\s+index \($i\) must be less than size \($size\)/;
            ++$stats{paired};
            push @events,$pair;
            last;
        }
    }
    return (\%stats,\@events);
}
1;
