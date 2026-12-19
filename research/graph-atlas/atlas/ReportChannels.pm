package ReportChannels;
use strict;
use warnings;
use Exporter 'import';
use ApacheFields qw(log_lines);
our @EXPORT_OK=qw(terms channels target_terms contains_terms observations);
my %skip=map {$_=>1} qw(org com net apache java lang impl abstract base default common exception error the that not this with and for get set has can from into you which new log test);

sub terms {
    my ($s)=@_;
    $s=~s/([A-Z]+)([A-Z][a-z])/$1 $2/g;
    $s=~s/([a-z])([A-Z])/$1 $2/g;
    my %words;
    for my $w (lc($s)=~/([a-z]{3,})/g) {
        $words{$w}=1 unless $skip{$w};
    }
    return \%words;
}

sub observations {
    my ($s)=@_;
    $s//='';
    my @log=log_lines($s);
    my (@exceptions,@frames);
    for my $l (split /\R/,$s) {
        if ($l=~/^\s*(?:Caused by:\s*|Suppressed:\s*|Exception in thread "[^"]+"\s*)?(?:[\w\$]+\.)+[\w\$]*(?:Exception|Error|Throwable)(?::|\s*$)/) {
            $l=~s/\s+at\s+[\w.\$]+\s*\(.*//;
            push @exceptions,substr($l,0,2000);
        } elsif ($l=~/^\s*at\s+(?:[\w.\@-]+\/)?([\w.\$<>]+\([\w\$]+\.java:\d+\))/) {
            push @frames,$1;
        }
    }
    return (\@log,\@exceptions,\@frames);
}

sub channels {
    my $s=shift // '';
    my ($l,$x,$f)=observations($s);
    my @log=@$l;
    my @exceptions=@$x;
    my @frames=@$f;
    return (
        [scalar @log,scalar @exceptions,scalar @frames],
        [map {terms($_)} join(' ',@log),join(' ',@log,@exceptions),join(' ',@log,@exceptions,@frames),$s]
    );
}

sub target_terms {
    my ($key)=@_;
    my ($stem,$name)=$key=~m{(?:^|/)([^/]+)\.java:\d+-\d+ (.+)$} or die $key;
    return [terms($name),terms($stem)];
}

sub contains_terms {
    my ($query,$target)=@_;
    return 0 if keys(%$target)<2;
    for my $w (keys %$target) {
        return 0 unless $query->{$w};
    }
    return 1;
}

1;
