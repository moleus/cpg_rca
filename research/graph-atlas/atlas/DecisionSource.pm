package DecisionSource;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(decisions deliveries);

sub predecessors {
    my ($tree,$tip)=@_;
    my @path;
    my $at=$tip;
    while ($at) {
        die "missing or cyclic predecessor" unless $tree->{$at} && @path<=24;
        unshift @path,$at;
        $at=$tree->{$at}[0];
    }
    return @path;
}

sub deliveries {
    my ($tree,$tip)=@_;
    my @path=predecessors($tree,$tip);
    my $root=shift @path;
    return unless $tree->{$root}[2] eq 'read';
    my $route=join ' ',map {join '/',@{$tree->{$_}}[1,2]} @path;
    my $field=qr{load/(?:instance|static) store/write assign/};
    my $arg=qr{use/parameter argument/};
    my $local=qr{use/local assign/};
    my $kind;
    if ($route=~m{\A${field}read ${arg}read ${local}call return/result\z}) {
        $kind='carried';
    } elsif ($route=~m{\A${field}read ${arg}call return/result\z}) {
        $kind='inline';
    } elsif ($route=~m{\A${field}call return/result\z}) {
        $kind='field';
    } elsif ($route=~m{\A${arg}(?:read ${local})?call return/result\z}) {
        $kind='parameter';
    } elsif ($route=~m{\A${local}call return/result\z}) {
        $kind='local';
    } else {
        return;
    }
    return [$kind,$root,0,1,join('.',@path)];
}

sub classify {
    my ($tree,$tip)=@_;
    my @path=predecessors($tree,$tip);
    my (undef,undef,$op,$name)=@{$tree->{$path[0]}};
    return unless $op eq 'throw' || $op eq 'call' && $name=~/\A(?:error|warn|warning|fatal|log)\z/i;
    my $root=shift @path;
    my $kind;
    my $guard=0;
    my ($edge,$start)=@{$tree->{$path[0]}}[1,2];
    if ($edge eq 'control' && $start eq 'guard') {
        $guard=shift @path;
        return unless @path && $tree->{$path[0]}[1] eq 'condition';
        $kind='predicate';
    } elsif ($edge eq 'operand') {
        $kind='argument';
    } else {
        return;
    }
    my $count=0;
    my $prev=$root;
    for my $id (@path) {
        my $how=$tree->{$id}[1];
        if ($how eq 'return') {
            return unless $tree->{$prev}[2] eq 'call' && $tree->{$id}[2] eq 'result';
            ++$count;
        } elsif ($how eq 'yield') {
            return unless $tree->{$prev}[2] eq 'result';
        } elsif ($id!=$path[0]) {
            return unless $how=~/\A(?:transform|assign|use)\z/;
        }
        $prev=$id;
    }
    return unless $count;
    return [$kind,$root,$guard,$count,join('.',@path)];
}

sub decisions {
    my ($input,$values,$collect,$match)=@_;
    $match //= \&classify;
    my $pattern=defined($values) ? qr/\A(?:P\t0\t|R\t|S\t|D\t)/ : qr/\A(?:P\t[34]\t|R\t|S\t|D\t)/;
    my (%stats,%decl,%tree,@hits,$digest,$methods);
    $methods=0;
    while (<$input>) {
        die "after digest" if defined $digest;
        next unless /$pattern/;
        chomp;
        if (/\AP\t/) {
            my (undef,$mode,$id,$parent,$how,$point)=split /\t/,$_,6;
            my ($file,$lo,$op,$name)=$point=~m{\A\Q$id\E\@(.+\.java):(-?\d+)/([^/]+)/(.*)\z};
            die "point $id" unless defined($name) && $id=~/^[1-9]\d*$/ && $parent=~/^\d+$/;
            die "duplicate point" if exists $tree{$mode}{$id};
            $tree{$mode}{$id}=[$parent,$how,$op,$name];
            push @hits,[$mode,$id,"$file:$lo $name"] if $op eq 'result' && $how eq 'return';
        } elsif (/\AR\t/) {
            my (undef,$id,$key,@metrics)=split /\t/,$_,11;
            die "method sequence" unless $id==++$methods;
            $collect->($id,$key,$metrics[6]) if $collect;
            $key=~s/:(-?\d+)-(-?\d+) /:$1 / or die "method key";
            push @{$decl{$key}},$id;
        } elsif (/\AS\t/) {
            my (undef,$key,$n)=split /\t/;
            die "duplicate statistic" if exists $stats{$key};
            $stats{$key}=$n;
        } elsif (/\AD\t([a-f0-9]{64})\z/) {
            $digest=$1;
        }
    }
    die "incomplete graph" unless defined($digest) && $stats{methods}==$methods;
    if (defined $values) {
        die "value traversal" unless $values==keys %{$tree{0}//{}};
    } else {
        die "log traversal" unless $stats{visited_log}==keys %{$tree{3}//{}};
        die "line traversal" unless $stats{visited_exact}==keys %{$tree{4}//{}};
    }
    my ($missing,$ambiguous)=(0,0);
    my @links;
    for my $hit (@hits) {
        my ($mode,$id,$key)=@$hit;
        my $route=$match->($tree{$mode},$id) or next;
        my $ids=$decl{$key}//[];
        if (!@$ids) { ++$missing; next }
        if (@$ids>1) { ++$ambiguous; next }
        push @links,[$mode,$ids->[0],$id,@$route];
    }
    return ([$digest,$methods,scalar(@hits),$missing,$ambiguous,scalar(@links)],@links);
}
1;
